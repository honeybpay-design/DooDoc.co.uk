"""Saved invoices: plan limits are enforced by the API, and one workspace can never reach another's invoices."""
import pytest

from app import entitlements
from tests.helpers import new_member, use_database, web, open_session
from app.models import AuditEvent, Invoice

BODY = {"number": "INV-001", "client_name": "Acme Ltd", "total": "120.00", "status": "draft", "data": {"lines": [{"d": "Work", "q": 1, "p": 100}]}}


@pytest.fixture()
def env(monkeypatch, tmp_path):
    use_database(tmp_path, monkeypatch)
    from tests.helpers import ENV
    for k, v in ENV.items():
        monkeypatch.setenv(k, v)


def test_anonymous_visitors_get_401(env):
    c = web()
    assert c.get("/v1/invoices").status_code == 401 and c.post("/v1/invoices", json=BODY).status_code == 401


def test_free_members_cannot_save_edit_or_mark_invoices_through_the_api(env):
    _, free = new_member()
    c = web(free)
    r = c.post("/v1/invoices", json=BODY)
    assert r.status_code == 402 and r.json()["detail"]["tier_required"] == "standard"
    _, plus = new_member("p@example.com", plan="standard")
    inv = web(plus).post("/v1/invoices", json=BODY).json()
    assert c.put(f"/v1/invoices/{inv['id']}", json=BODY).status_code in (402, 404)
    assert c.patch(f"/v1/invoices/{inv['id']}/status", json={"status": "paid"}).status_code in (402, 404)
    assert c.get("/v1/invoices").json() == {"tier": "free", "limit": 0, "can_save": False, "invoices": []}
    with open_session() as s:
        assert s.query(Invoice).count() == 1


def test_plus_can_create_list_edit_mark_paid_and_delete(env):
    _, token = new_member(plan="standard")
    c = web(token)
    made = c.post("/v1/invoices", json=BODY)
    assert made.status_code == 201
    inv = made.json()
    assert inv["total"] == "120.00" and inv["data"] == BODY["data"]
    assert [i["number"] for i in c.get("/v1/invoices").json()["invoices"]] == ["INV-001"]
    edited = c.put(f"/v1/invoices/{inv['id']}", json={**BODY, "client_name": "Acme Group", "total": "150.50", "status": "sent"}).json()
    assert edited["client_name"] == "Acme Group" and edited["total"] == "150.50" and edited["status"] == "sent"
    assert c.get(f"/v1/invoices/{inv['id']}").json()["data"] == BODY["data"]         # reload-safe: the builder state comes back whole
    assert c.patch(f"/v1/invoices/{inv['id']}/status", json={"status": "paid"}).json()["status"] == "paid"
    assert c.get(f"/v1/invoices/{inv['id']}").json()["data"]["status"] == "paid"
    assert c.delete(f"/v1/invoices/{inv['id']}").status_code == 204
    assert c.get(f"/v1/invoices/{inv['id']}").status_code == 404
    with open_session() as s:
        assert [a.action for a in s.query(AuditEvent).filter_by(entity="invoice").order_by(AuditEvent.at)] == ["create", "update", "status", "delete"]


def test_plus_has_a_limit_and_pro_does_not(env, monkeypatch):
    monkeypatch.setattr(entitlements, "INVOICE_LIMIT", {"free": 0, "standard": 2, "pro": None})
    _, plus = new_member(plan="standard")
    c = web(plus)
    assert [c.post("/v1/invoices", json=BODY).status_code for _ in range(3)] == [201, 201, 402]
    assert c.post("/v1/invoices", json=BODY).json()["detail"]["tier_required"] == "pro"
    _, pro = new_member("pro@example.com", plan="pro")
    assert all(web(pro).post("/v1/invoices", json=BODY).status_code == 201 for _ in range(5))


def test_second_user_never_sees_or_touches_the_first_users_invoices(env):
    _, a = new_member("a@example.com", plan="standard")
    _, b = new_member("b@example.com", plan="pro")
    mine = web(a).post("/v1/invoices", json=BODY).json()
    other = web(b)
    assert other.get("/v1/invoices").json()["invoices"] == []
    assert other.get(f"/v1/invoices/{mine['id']}").status_code == 404
    assert other.put(f"/v1/invoices/{mine['id']}", json=BODY).status_code == 404
    assert other.patch(f"/v1/invoices/{mine['id']}/status", json={"status": "paid"}).status_code == 404
    assert other.delete(f"/v1/invoices/{mine['id']}").status_code == 404
    assert len(web(a).get("/v1/invoices").json()["invoices"]) == 1


def test_a_lapsed_member_keeps_access_to_their_own_data_but_cannot_add_or_change(env):
    _, token = new_member(plan="standard")
    c = web(token)
    inv = c.post("/v1/invoices", json=BODY).json()
    with open_session() as s:
        from app.models import Subscription
        from app.db import set_tenant
        sub = s.query(Subscription).one()
        set_tenant(s, sub.tenant_id)
        sub.status = "canceled"
        s.commit()
    assert c.get("/v1/invoices").json()["can_save"] is False and len(c.get("/v1/invoices").json()["invoices"]) == 1
    assert c.get(f"/v1/invoices/{inv['id']}").status_code == 200
    assert c.post("/v1/invoices", json=BODY).status_code == 402
    assert c.put(f"/v1/invoices/{inv['id']}", json=BODY).status_code == 402
    assert c.delete(f"/v1/invoices/{inv['id']}").status_code == 204


@pytest.mark.parametrize("bad", [{"number": ""}, {"status": "void"}, {"total": "-1"}, {"total": "abc"}, {"data": "x"}, {"client_name": "x" * 201}])
def test_bad_input_is_rejected(env, bad):
    _, token = new_member(plan="standard")
    assert web(token).post("/v1/invoices", json={**BODY, **bad}).status_code == 422


def test_oversized_invoices_are_refused(env):
    _, token = new_member(plan="standard")
    assert web(token).post("/v1/invoices", json={**BODY, "data": {"blob": "x" * 200_000}}).status_code == 413
