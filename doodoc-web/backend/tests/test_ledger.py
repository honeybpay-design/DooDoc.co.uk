import uuid

import pytest

A = {"X-Dev-Tenant": "tenant-a"}
B = {"X-Dev-Tenant": "tenant-b"}


def grant_plus(tenant_id, plan="standard"):
    """Give a local dev workspace a stored Plus subscription (recording transactions is a Plus feature)."""
    from datetime import UTC, datetime, timedelta

    from sqlalchemy.orm import Session

    from app import db
    from app.models import BillingCustomer, Subscription, Tenant
    with Session(db.get_engine()) as s:
        if s.get(Tenant, tenant_id) is None:
            s.add(Tenant(id=tenant_id, name=f"local-{tenant_id}"))
        s.add(BillingCustomer(stripe_customer_id=f"cus_{tenant_id}", tenant_id=tenant_id))
        s.add(Subscription(tenant_id=tenant_id, stripe_customer_id=f"cus_{tenant_id}", stripe_subscription_id=f"sub_{tenant_id}",
                           plan=plan, interval="month", status="active", cancel_at_period_end=False, last_event_at=0,
                           current_period_end=datetime.now(UTC) + timedelta(days=20)))
        s.commit()


@pytest.fixture(autouse=True)
def _plus_members(client):
    grant_plus("tenant-a")
    grant_plus("tenant-b")


def tx(client, headers=A, key=None, **over):
    body = {"occurred_on": "2026-07-01", "kind": "income", "amount": "1200.50", **over}
    return client.post("/v1/transactions", json=body,
                       headers={**headers, "Idempotency-Key": key or uuid.uuid4().hex})


def test_create_and_summary_in_pence(client):
    assert tx(client).status_code == 200
    assert tx(client, kind="expense", amount="200.25").status_code == 200
    s = client.get("/v1/financial/summary", headers=A).json()
    assert (s["income"], s["expenses"], s["net"]) == ("1200.50", "200.25", "1000.25")


def test_transfers_are_not_income_or_expense(client):
    tx(client, kind="transfer", amount="500.00")
    s = client.get("/v1/financial/summary", headers=A).json()
    assert (s["income"], s["expenses"]) == ("0.00", "0.00")


def test_rejects_sub_penny_and_non_positive(client):
    assert tx(client, amount="1.005").status_code == 422
    assert tx(client, amount="0").status_code == 422
    assert tx(client, amount="-5").status_code == 422


def test_tenant_isolation(client):
    t = tx(client).json()
    assert client.get("/v1/transactions", headers=B).json() == []
    assert client.get("/v1/financial/summary", headers=B).json()["income"] == "0.00"
    # tenant B cannot correct tenant A's transaction
    assert tx(client, headers=B, corrects_id=t["id"]).status_code == 404


def test_idempotency_replay_and_conflict(client):
    r1 = tx(client, key="idem-key-0001")
    r2 = tx(client, key="idem-key-0001")
    assert r1.json()["id"] == r2.json()["id"]
    assert len(client.get("/v1/transactions", headers=A).json()) == 1
    assert tx(client, key="idem-key-0001", amount="9.00").status_code == 409


def test_same_key_different_tenants_is_independent(client):
    assert tx(client, headers=A, key="shared-key-1").status_code == 200
    assert tx(client, headers=B, key="shared-key-1").status_code == 200


def test_correction_supersedes_without_overwriting(client):
    orig = tx(client, amount="100.00").json()
    fixed = tx(client, amount="150.00", corrects_id=orig["id"]).json()
    assert fixed["corrects_id"] == orig["id"]
    listed = client.get("/v1/transactions", headers=A).json()
    assert [t["id"] for t in listed] == [fixed["id"]]
    assert client.get("/v1/financial/summary", headers=A).json()["income"] == "150.00"
    assert tx(client, amount="99.00", corrects_id=orig["id"]).status_code == 409  # already corrected


def test_audit_event_written(client):
    from sqlalchemy import select
    from sqlalchemy.orm import Session

    from app import db
    from app.models import AuditEvent
    t = tx(client).json()
    with Session(db.get_engine()) as s:
        ev = s.scalars(select(AuditEvent)).all()
    assert [(e.tenant_id, e.action, e.entity_id) for e in ev] == [("tenant-a", "create", t["id"])]


def test_fails_closed_without_tenant_or_outside_local(client, monkeypatch):
    assert client.get("/v1/transactions").status_code == 401
    monkeypatch.setenv("ENVIRONMENT", "dev")
    monkeypatch.delenv("DATABASE_URL")  # as deployed today: no database configured
    assert client.get("/v1/transactions", headers=A).status_code == 401
    assert client.post("/v1/transactions", headers={**A, "Idempotency-Key": "k" * 10},
                       json={"occurred_on": "2026-07-01", "kind": "income", "amount": "1"}).status_code == 401


def test_unset_environment_fails_closed_like_production(client, monkeypatch):
    """Dev shortcuts (trusting X-Dev-Tenant) need ENVIRONMENT=local to be set explicitly."""
    monkeypatch.delenv("ENVIRONMENT")
    assert client.get("/v1/transactions", headers=A).status_code == 401
    monkeypatch.setenv("ENVIRONMENT", "Local")  # near-miss spelling is not "local" either
    assert client.get("/v1/transactions", headers=A).status_code == 401


def test_no_database_url_outside_explicit_local_is_an_error(monkeypatch):
    import pytest
    from app.config import get_settings
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("ENVIRONMENT", raising=False)
    with pytest.raises(RuntimeError):
        get_settings()
    monkeypatch.setenv("ENVIRONMENT", "local")
    assert get_settings().database_url.startswith("sqlite")


def test_free_workspace_cannot_record_but_can_read(client):
    free = {"X-Dev-Tenant": "tenant-free"}
    assert tx(client, headers=free).status_code == 402
    assert client.get("/v1/transactions", headers=free).json() == []


STATEMENT = "Date,Description,Amount\n01/07/2026,Trainline,-40.00\n02/07/2026,Client A,500.00\n"


def _import(client, text=STATEMENT, headers=A, **extra):
    return client.post("/v1/transactions/import", json={"csv": text, **extra}, headers=headers)


def test_import_dry_run_stores_nothing_then_import_then_repeat_adds_nothing(client):
    r = _import(client, dry_run=True).json()
    assert (r["imported"], r["income"], r["expenses"]) == (2, "500.00", "40.00")
    assert client.get("/v1/transactions", headers=A).json() == []
    assert _import(client).json()["imported"] == 2
    again = _import(client).json()
    assert (again["imported"], again["duplicates"]) == (0, 2)
    rows = client.get("/v1/transactions", headers=A).json()
    assert len(rows) == 2 and {r["provenance"] for r in rows} == {"bank_import"}
    assert client.get("/v1/transactions?month=2026-06", headers=A).json() == []
    assert client.get("/v1/transactions", headers=B).json() == []   # another workspace sees none of it


def test_import_needs_plus_and_rejects_a_bad_file(client):
    assert _import(client, headers={"X-Dev-Tenant": "tenant-free"}).status_code == 402
    assert _import(client, text="nonsense").status_code == 422


def test_monthly_endpoint_is_plus_only_and_validates_the_month(client):
    free = {"X-Dev-Tenant": "tenant-free"}
    assert client.get("/v1/financial/monthly", headers=free).status_code == 402
    assert client.get("/v1/financial/monthly?month=2999-01", headers=A).status_code == 422
    assert client.get("/v1/financial/monthly?month=bad", headers=A).status_code == 422
    body = client.get("/v1/financial/monthly", headers=A).json()
    assert body["partial"] is True and "Travel" in body["categories_suggested"]["expense"]


def test_monthly_endpoint_end_to_end(client):
    _import(client, "Date,Description,Amount\n05/06/2026,Trainline,-100\n05/07/2026,Trainline,-420\n06/07/2026,Client,2000\n")
    s = client.get("/v1/financial/monthly?month=2026-07", headers=A).json()
    assert s["expenses"] == "420.00" and s["previous"]["expenses"] == "100.00"
    assert any(a["level"] == "warn" and "Travel" in a["text"] for a in s["alerts"])
