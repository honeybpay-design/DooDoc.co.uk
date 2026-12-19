"""Row-level security on a real PostgreSQL (SQLite has no RLS, so the other tests cannot prove this).

Skipped unless TEST_PG_ADMIN_URL points at a throwaway PostgreSQL superuser connection, e.g.
  TEST_PG_ADMIN_URL=postgresql+psycopg://postgres@localhost:5432/postgres pytest tests/test_rls_postgres.py
The test creates its own database and a non-superuser role "doodoc_app" (superusers bypass RLS, so the app must never connect as one),
runs the real Alembic migrations, then drives the API as that role.
"""
import os
import time

import pytest
from sqlalchemy import create_engine, text

ADMIN = os.environ.get("TEST_PG_ADMIN_URL")
pytestmark = pytest.mark.skipif(not ADMIN, reason="TEST_PG_ADMIN_URL not set")


@pytest.fixture()
def pg(monkeypatch):
    from alembic import command
    from alembic.config import Config
    from sqlalchemy.engine import make_url
    name = f"rls_{int(time.time())}"
    admin = create_engine(ADMIN, isolation_level="AUTOCOMMIT")
    with admin.connect() as c:
        c.execute(text(f"CREATE DATABASE {name}"))
        c.execute(text("DO $$ BEGIN IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname='doodoc_app') THEN "
                       "CREATE ROLE doodoc_app LOGIN PASSWORD 'app' NOSUPERUSER NOBYPASSRLS; END IF; END $$"))
    owner_url = make_url(ADMIN).set(database=name)
    monkeypatch.setenv("ENVIRONMENT", "local")
    monkeypatch.setenv("DATABASE_URL", owner_url.render_as_string(hide_password=False))
    command.upgrade(Config("alembic.ini"), "head")        # the real migrations, as the owner
    own = create_engine(owner_url)
    with own.begin() as c:
        c.execute(text("GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO doodoc_app"))
    app_url = owner_url.set(username="doodoc_app", password="app")
    from app import db
    monkeypatch.setenv("DATABASE_URL", app_url.render_as_string(hide_password=False))
    db.reset_engine()
    yield app_url
    db.reset_engine()
    own.dispose()
    with admin.connect() as c:
        c.execute(text(f"DROP DATABASE {name} WITH (FORCE)"))


def test_tenant_tables_are_invisible_without_a_tenant_and_isolated_with_one(pg):
    from app.db import open_session, set_tenant
    from app.models import Invoice, Membership, Subscription, Tenant, User
    from tests.helpers import new_member
    a, _ = new_member("a@example.com", plan="standard")
    b, _ = new_member("b@example.com", plan="pro")
    with open_session() as s:   # deny by default: no tenant bound, nothing is visible
        for model in (Tenant, Membership, Subscription, Invoice):
            assert s.query(model).count() == 0, model.__name__
    with open_session() as s:
        set_tenant(s, a)
        assert [t.id for t in s.query(Tenant)] == [a] and s.query(Subscription).one().plan == "standard"
        # writing a row for another tenant is refused by the policy itself
        with pytest.raises(Exception, match="row-level security"):
            s.add(Invoice(tenant_id=b, number="X", data={}))
            s.flush()


def test_api_isolation_end_to_end_on_postgres(pg):
    from tests.helpers import ENV, new_member, web
    for k, v in ENV.items():
        os.environ[k] = v
    a, tok_a = new_member("a@example.com", plan="standard")
    b, tok_b = new_member("b@example.com", plan="standard")
    body = {"number": "INV-1", "client_name": "Acme", "total": "10.00", "data": {"x": 1}}
    mine = web(tok_a).post("/v1/invoices", json=body)
    assert mine.status_code == 201
    theirs = web(tok_b)
    assert theirs.get("/v1/invoices").json()["invoices"] == []
    assert theirs.get(f"/v1/invoices/{mine.json()['id']}").status_code == 404
    assert theirs.delete(f"/v1/invoices/{mine.json()['id']}").status_code == 404
    assert len(web(tok_a).get("/v1/invoices").json()["invoices"]) == 1
    assert web(tok_a).get("/v1/academy/lessons/allowable-expenses").status_code == 200


def test_first_sign_in_and_stripe_webhook_work_under_row_level_security(pg, monkeypatch):
    import json
    from datetime import UTC, datetime, timedelta

    from app import membership
    from app.accounts import provision, sessions
    from app.db import open_session
    from app.models import Subscription
    from tests.helpers import ENV, FakeGateway, event_sub, web
    for k, v in ENV.items():
        monkeypatch.setenv(k, v)
    with open_session() as s:
        user, tenant = provision.user_and_workspace(s, "sub-new", "new@example.com")
        token = sessions.create(s, user.id, tenant)
        s.commit()
    from app.billing.settings import load_settings
    gw = FakeGateway(load_settings())
    monkeypatch.setattr(membership, "get_gateway", lambda: gw)
    c = web(token)
    assert c.get("/v1/billing/status").json()["tier"] == "free"
    event = {"id": "evt_pg", "type": "customer.subscription.created", "created": int(datetime.now(UTC).timestamp()),
             "data": {"object": event_sub("sub_pg", "cus_pg", tenant=tenant, end=datetime.now(UTC) + timedelta(days=5))}}
    body = json.dumps(event)
    assert web().post("/v1/webhooks/stripe", content=body, headers={"stripe-signature": "good"}).status_code == 200
    assert web().post("/v1/webhooks/stripe", content=body, headers={"stripe-signature": "good"}).status_code == 200   # replay
    assert c.get("/v1/billing/status").json()["tier"] == "standard"
    with open_session() as s:   # the app role sees no subscription without a tenant bound
        assert s.query(Subscription).count() == 0


def test_erase_and_delete_account_work_under_row_level_security_and_foreign_keys(pg, monkeypatch):
    """SQLite enforces neither, so the order of the deletes is only proved here."""
    from sqlalchemy import func, select

    from app import membership
    from app.accounts import data as data_api
    from app.db import open_session, set_tenant
    from app.models import Invoice, Membership, Subscription, Tenant, Transaction, User
    from tests.helpers import ENV, FakeGateway, new_member, web
    for k, v in ENV.items():
        monkeypatch.setenv(k, v)
    data_api.limiter.hits.clear()
    from app.billing.settings import load_settings
    gw = FakeGateway(load_settings())
    monkeypatch.setattr(membership, "get_gateway", lambda: gw)
    a, tok_a = new_member("a@example.com", plan="standard")
    b, tok_b = new_member("b@example.com", plan="standard")
    for tenant in (a, b):
        with open_session() as s:
            set_tenant(s, tenant)
            first = Transaction(tenant_id=tenant, occurred_on="2026-07-01", kind="expense", amount_pence=100)
            s.add(first)
            s.flush()
            s.add(Transaction(tenant_id=tenant, occurred_on="2026-07-01", kind="expense", amount_pence=200, corrects_id=first.id))
            s.add(Invoice(tenant_id=tenant, number="1", data={}))
            s.commit()
    ca = web(tok_a)
    assert ca.get("/v1/account/export").status_code == 200
    assert ca.post("/v1/account/erase", json={"confirm": "DELETE"}).json()["erased"]["transactions"] == 2
    assert ca.post("/v1/account/delete", json={"confirm": "DELETE"}).status_code == 200
    with open_session() as s:
        assert s.scalar(select(func.count()).select_from(User)) == 1     # b only; users has no row-level security
        set_tenant(s, a)
        assert s.get(Tenant, a).name == "Deleted workspace" and s.get(Subscription, a) is not None
        assert s.scalar(select(func.count()).select_from(Membership)) == 0
    with open_session() as s:
        set_tenant(s, b)
        assert s.scalar(select(func.count()).select_from(Transaction)) == 2 and s.scalar(select(func.count()).select_from(Invoice)) == 1
    assert web(tok_b).get("/v1/auth/status").json()["signed_in"] is True
