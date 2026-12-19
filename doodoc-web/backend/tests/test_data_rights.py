"""The member's control over their own data: download, erase, delete the account. Other members must never be touched."""
import json

import pytest
from sqlalchemy import func, select

from app import membership
from app.accounts import data as data_api
from app.models import AuditEvent, Invoice, Membership, Subscription, Tenant, Transaction, User, UserSession
from tests.helpers import ENV, FakeGateway, new_member, open_session, set_tenant, use_database, web


@pytest.fixture()
def env(monkeypatch, tmp_path):
    use_database(tmp_path, monkeypatch)
    for k, v in ENV.items():
        monkeypatch.setenv(k, v)
    membership.reset_for_tests()
    data_api.limiter.hits.clear()
    from app.billing.settings import load_settings
    gw = FakeGateway(load_settings())
    monkeypatch.setattr(membership, "get_gateway", lambda: gw)
    yield gw
    membership.reset_for_tests()


class Mailbox:
    def __init__(self): self.sent = []
    def send(self, to, subject, body): self.sent.append((to, subject, body))


@pytest.fixture()
def mailbox(monkeypatch):
    box = Mailbox()
    monkeypatch.setattr(data_api, "load_mailer", lambda: box)
    return box


def age_session(token, minutes):
    """Make the sign-in look `minutes` old, as if the member signed in a while ago."""
    import hashlib
    from datetime import UTC, datetime, timedelta
    with open_session() as s:
        row = s.get(UserSession, hashlib.sha256(token.encode()).hexdigest())
        row.created_at = datetime.now(UTC) - timedelta(minutes=minutes)
        s.commit()


def fill(tenant_id, tag="a"):
    with open_session() as s:
        set_tenant(s, tenant_id)
        first = Transaction(tenant_id=tenant_id, occurred_on="2026-07-01", kind="expense", amount_pence=1000, category="Travel", description=f"{tag}-train")
        s.add(first)
        s.flush()
        s.add_all([
            Transaction(tenant_id=tenant_id, occurred_on="2026-07-01", kind="expense", amount_pence=1500, category="Travel", description=f"{tag}-train", corrects_id=first.id),
            Transaction(tenant_id=tenant_id, occurred_on="2026-07-02", kind="income", amount_pence=50000, category="Sales", description="=HYPERLINK(\"http://evil\")", provenance="bank_import"),
            Transaction(tenant_id=tenant_id, occurred_on="2026-07-03", kind="transfer", amount_pence=999, description="own account"),
            Invoice(tenant_id=tenant_id, number=f"{tag}-1", client_name=f"{tag} client", total_pence=12000, data={"lines": []}),
            AuditEvent(tenant_id=tenant_id, actor="x", action="create", entity="transaction", entity_id="t1"),
        ])
        s.commit()


def count(model, tenant_id):
    with open_session() as s:
        set_tenant(s, tenant_id)
        return s.scalar(select(func.count()).select_from(model).where(model.tenant_id == tenant_id))


def test_anonymous_visitors_are_refused(env):
    c = web()
    assert c.get("/v1/account/export").status_code == 401
    assert c.get("/v1/account/export/transactions.csv").status_code == 401
    assert c.post("/v1/account/erase", json={"confirm": "DELETE"}).status_code == 401
    assert c.post("/v1/account/delete", json={"confirm": "DELETE"}).status_code == 401


def test_export_holds_only_the_callers_data_and_is_a_download(env):
    a, tok_a = new_member("a@example.com")
    b, _ = new_member("b@example.com")
    fill(a, "a"); fill(b, "b")
    r = web(tok_a).get("/v1/account/export")
    assert r.status_code == 200 and "attachment" in r.headers["content-disposition"]
    body = r.json()
    assert body["account"]["email"] == "a@example.com"
    assert {t["description"] for t in body["transactions"] if t["type"] == "expense"} == {"a-train"}
    assert [i["number"] for i in body["invoices"]] == ["a-1"]
    assert "b-train" not in json.dumps(body) and "b client" not in json.dumps(body)
    assert sum(t["replaced_by_a_later_correction"] for t in body["transactions"]) == 1


def test_csv_applies_corrections_marks_transfers_and_defuses_formulas(env):
    a, tok = new_member()
    fill(a)
    text = web(tok).get("/v1/account/export/transactions.csv").text
    lines = text.lstrip("\ufeff").splitlines()
    assert lines[0].startswith("Date,Type,Amount (GBP)")
    assert any("15.00" in l and "Money out" in l for l in lines) and not any(",10.00," in l for l in lines)
    assert any("Transfer (not counted)" in l for l in lines)
    assert "'=HYPERLINK" in text and ',"=HYPERLINK' not in text and ",=HYPERLINK" not in text


def test_a_lapsed_free_member_can_still_download_everything(env):
    a, tok = new_member()      # free: no subscription
    fill(a)
    assert web(tok).get("/v1/account/export").status_code == 200


def test_erase_needs_the_confirmation_word_then_removes_only_the_callers_content(env):
    a, tok_a = new_member("a@example.com", plan="standard")
    b, tok_b = new_member("b@example.com", plan="standard")
    fill(a, "a"); fill(b, "b")
    c = web(tok_a)
    assert c.post("/v1/account/erase", json={"confirm": "delete me"}).status_code == 400
    assert c.post("/v1/account/erase", json={}).status_code == 400
    assert count(Transaction, a) == 4
    r = c.post("/v1/account/erase", json={"confirm": "DELETE"})
    assert r.status_code == 200 and r.json()["erased"] == {"transactions": 4, "invoices": 1, "documents": 0}
    assert count(Transaction, a) == 0 and count(Invoice, a) == 0
    assert count(Transaction, b) == 4 and count(Invoice, b) == 1                    # the other member is untouched
    assert c.get("/v1/auth/status").json()["signed_in"] is True                      # still signed in, membership kept
    assert c.get("/v1/auth/status").json()["tier"] == "standard"
    with open_session() as s:
        set_tenant(s, a)
        assert [e.action for e in s.scalars(select(AuditEvent).where(AuditEvent.tenant_id == a))] == ["erase_data"]


def test_delete_account_cancels_the_membership_first_then_removes_the_person_and_keeps_payment_records(env):
    a, tok_a = new_member("a@example.com", plan="standard")
    b, tok_b = new_member("b@example.com", plan="standard")
    fill(a, "a"); fill(b, "b")
    c = web(tok_a)
    assert c.post("/v1/account/delete", json={"confirm": "no"}).status_code == 400
    r = c.post("/v1/account/delete", json={"confirm": "DELETE"})
    assert r.status_code == 200 and r.json()["deleted"] is True and r.json()["billing_records_kept"] is True
    assert env.cancelled == [f"sub_{a[:8]}"]
    assert "doodoc_session" in r.headers.get("set-cookie", "")
    assert web(tok_a).get("/v1/auth/status").json()["signed_in"] is False           # the old session is dead
    with open_session() as s:
        assert s.scalar(select(User).where(User.email == "a@example.com")) is None
        assert s.scalar(select(func.count()).select_from(UserSession)) == 1         # only b's session is left
        set_tenant(s, a)
        assert s.get(Tenant, a).name == "Deleted workspace"
        assert s.get(Subscription, a) is not None                                   # payment record kept (6 years)
        assert s.scalar(select(func.count()).select_from(Membership).where(Membership.tenant_id == a)) == 0
    assert count(Transaction, a) == 0 and count(Invoice, a) == 0
    assert count(Transaction, b) == 4 and web(tok_b).get("/v1/auth/status").json()["email"] == "b@example.com"


def test_if_stripe_cannot_cancel_nothing_is_deleted(env):
    a, tok = new_member(plan="standard")
    fill(a)
    env.cancel_fails = True
    r = web(tok).post("/v1/account/delete", json={"confirm": "DELETE"})
    assert r.status_code == 502 and "nothing was deleted" in r.json()["detail"]
    assert count(Transaction, a) == 4
    assert web(tok).get("/v1/auth/status").json()["signed_in"] is True


def test_without_a_payment_gateway_an_active_membership_blocks_deletion(env, monkeypatch):
    a, tok = new_member(plan="standard")
    monkeypatch.setattr(membership, "get_gateway", lambda: None)
    assert web(tok).post("/v1/account/delete", json={"confirm": "DELETE"}).status_code == 503
    assert count(Transaction, a) == 0 and web(tok).get("/v1/auth/status").json()["signed_in"] is True


def test_a_free_member_with_no_billing_history_leaves_nothing_behind(env):
    a, tok = new_member("free@example.com")
    fill(a)
    r = web(tok).post("/v1/account/delete", json={"confirm": "DELETE"})
    assert r.status_code == 200 and r.json()["billing_records_kept"] is False and env.cancelled == []
    with open_session() as s:
        assert s.get(Tenant, a) is None
        assert s.scalar(select(func.count()).select_from(User)) == 0


def test_an_already_ended_membership_is_not_cancelled_again(env, monkeypatch):
    a, tok = new_member(plan="pro", status="canceled")
    monkeypatch.setattr(membership, "get_gateway", lambda: None)   # Stripe not needed: nothing can bill any more
    assert web(tok).post("/v1/account/delete", json={"confirm": "DELETE"}).status_code == 200


def test_sensitive_actions_need_a_sign_in_from_the_last_ten_minutes(env, mailbox, caplog):
    a, tok = new_member("a@example.com", plan="standard")
    fill(a)
    age_session(tok, 11)
    c = web(tok)
    with caplog.at_level("WARNING", logger="doodoc.security"):
        for r in (c.get("/v1/account/export"), c.get("/v1/account/export/transactions.csv"),
                  c.post("/v1/account/erase", json={"confirm": "DELETE"}), c.post("/v1/account/delete", json={"confirm": "DELETE"})):
            assert r.status_code == 403 and r.json()["detail"]["code"] == "reauth_required"
    assert count(Transaction, a) == 4 and env.cancelled == [] and mailbox.sent == []      # nothing happened, nobody was told
    assert caplog.text.count("SECURITY event=reauth_required") == 4 and "a@example.com" not in caplog.text
    assert c.get("/v1/account/recent-sign-in").json() == {"recent": False, "valid_for_seconds": 0}
    assert c.get("/v1/auth/status").json()["signed_in"] is True                            # ordinary use is not affected


def test_a_fresh_sign_in_unlocks_them_and_the_window_is_reported(env, mailbox):
    a, tok = new_member("a@example.com")
    fill(a)
    age_session(tok, 9)
    c = web(tok)
    left = c.get("/v1/account/recent-sign-in").json()
    assert left["recent"] is True and 0 < left["valid_for_seconds"] <= 60
    assert c.get("/v1/account/export").status_code == 200
    age_session(tok, 1)
    assert c.post("/v1/account/erase", json={"confirm": "DELETE"}).status_code == 200


def test_the_member_is_emailed_about_each_sensitive_action(env, mailbox, caplog):
    a, tok = new_member("a@example.com", plan="standard")
    fill(a)
    c = web(tok)
    c.get("/v1/account/export"); c.get("/v1/account/export/transactions.csv")
    c.post("/v1/account/erase", json={"confirm": "DELETE"})
    c.post("/v1/account/delete", json={"confirm": "DELETE"})
    assert [m[1] for m in mailbox.sent] == ["A copy of your DooDoc data was downloaded"] * 2 + ["Your DooDoc data was erased", "Your DooDoc account was deleted"]
    assert {m[0] for m in mailbox.sent} == {"a@example.com"}
    assert "If it was not you" in mailbox.sent[0][2] and "UTC" in mailbox.sent[0][2]
    assert "a@example.com" not in caplog.text


def test_a_broken_mailer_never_blocks_or_undoes_the_action(env, monkeypatch):
    class Broken:
        def send(self, *a): raise OSError("smtp down")
    monkeypatch.setattr(data_api, "load_mailer", lambda: Broken())
    a, tok = new_member("a@example.com")
    fill(a)
    assert web(tok).post("/v1/account/erase", json={"confirm": "DELETE"}).status_code == 200
    assert count(Transaction, a) == 0
    monkeypatch.setattr(data_api, "load_mailer", lambda: None)    # and no mailer at all is fine too
    assert web(tok).get("/v1/account/export").status_code == 200
