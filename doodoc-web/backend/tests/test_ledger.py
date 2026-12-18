import uuid

A = {"X-Dev-Tenant": "tenant-a"}
B = {"X-Dev-Tenant": "tenant-b"}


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
