import json
from datetime import UTC, datetime, timedelta

import pytest

from app import membership
from app.billing.api import limiter
from app.entitlements import tier_of
from app.models import BillingCustomer, Subscription, WebhookEvent
from tests.helpers import (ENV, ORIGIN, FakeGateway, FakeMailer, clear_env, event_sub, new_member, stripe_sub, use_database, web)
from tests.helpers import open_session, set_tenant

CONSENT = {"consent_immediate_access": True, "legal_version": "1.2 (19 December 2026)"}
PAID_SESSION = {"status": "complete", "payment_status": "paid", "customer": "cus_123", "mode": "subscription",
                "subscription": "sub_123", "email": "member@example.com", "client_reference_id": None,
                "metadata": {"plan": "standard", "interval": "month", "immediate_access_consent_at": "2026-12-18 10:00 UTC"}}


@pytest.fixture()
def billing(monkeypatch, tmp_path):
    use_database(tmp_path, monkeypatch)
    for k, v in ENV.items():
        monkeypatch.setenv(k, v)
    membership.reset_for_tests()
    limiter.hits.clear()
    from app.accounts.api import limiter as auth_limiter
    auth_limiter.hits.clear()
    from app.billing.settings import load_settings
    gw = FakeGateway(load_settings())
    monkeypatch.setattr(membership, "get_gateway", lambda: gw)
    from app.billing import api
    gw.mailer = FakeMailer()
    monkeypatch.setattr(api, "load_mailer", lambda: gw.mailer)   # membership only opens when email works
    api._confirmed.clear()
    yield gw
    membership.reset_for_tests()


def stored(tenant_id):
    with open_session() as s:
        set_tenant(s, tenant_id)
        return s.get(Subscription, tenant_id)


def post_event(typ, obj, event_id, created=None, sig="good", previous=None):
    event = {"id": event_id, "type": typ, "created": created or int(datetime.now(UTC).timestamp()),
             "data": {"object": obj, **({"previous_attributes": previous} if previous is not None else {})}}
    return web().post("/v1/webhooks/stripe", content=json.dumps(event), headers={"stripe-signature": sig})


# ---- off by default / fail clean ----

def test_billing_off_by_default_keeps_everything_locked_and_the_app_up(monkeypatch, tmp_path):
    use_database(tmp_path, monkeypatch)
    clear_env(monkeypatch)
    _, token = new_member()
    c = web(token)
    assert c.get("/v1/health").json() == {"status": "ok"}
    assert c.get("/v1/billing/status").json() == {"enabled": False, "tier": "free", "signed_in": True}
    assert c.post("/v1/billing/checkout", json={"plan": "pro", "interval": "month", **CONSENT}).status_code == 503
    assert c.post("/v1/billing/portal").status_code == 503
    assert c.post("/v1/webhooks/stripe", content=b"{}", headers={"stripe-signature": "x"}).status_code == 503
    assert c.get("/v1/academy/lessons/allowable-expenses").status_code == 402


def test_short_session_secret_disables_billing(monkeypatch, billing):
    monkeypatch.setenv("SESSION_SECRET", "too-short")
    assert web().get("/v1/billing/status").json()["enabled"] is False


def test_membership_does_not_open_without_sign_in_configured(monkeypatch, billing):
    monkeypatch.delenv("OIDC_CLIENT_SECRET")
    assert web().get("/v1/billing/status").json()["enabled"] is False


# ---- checkout ----

def test_checkout_needs_a_signed_in_member(billing):
    r = web().post("/v1/billing/checkout", json={"plan": "standard", "interval": "month", **CONSENT})
    assert r.status_code == 401 and billing.checkouts == []


def test_checkout_is_bound_to_the_workspace_and_uses_the_servers_price(billing):
    tenant, token = new_member("buyer@example.com")
    r = web(token).post("/v1/billing/checkout", json={"plan": "pro", "interval": "year", **CONSENT})
    assert r.status_code == 200 and r.json()["url"].startswith("https://checkout.stripe.test")
    c = billing.checkouts[0]
    assert c["price"] == "price_py" and c["client_reference_id"] == tenant and c["metadata"]["tenant_id"] == tenant
    assert c["customer_email"] == "buyer@example.com" and c["customer"] is None
    assert "{CHECKOUT_SESSION_ID}" in c["success_url"] and c["success_url"].startswith(ORIGIN + "/")


def test_checkout_rejects_unknown_plans_and_ignores_client_supplied_prices(billing):
    _, token = new_member()
    c = web(token)
    assert c.post("/v1/billing/checkout", json={"plan": "gold", "interval": "month", **CONSENT}).status_code == 422
    assert c.post("/v1/billing/checkout", json={"plan": "pro", "interval": "month", "price": "price_evil", **CONSENT}).status_code == 200
    assert billing.checkouts[0]["price"] == "price_pm"


def test_checkout_reuses_the_stripe_customer_of_a_returning_workspace(billing):
    _, token = new_member(plan="standard", status="canceled", customer="cus_old")
    assert web(token).post("/v1/billing/checkout", json={"plan": "pro", "interval": "month", **CONSENT}).status_code == 200
    assert billing.checkouts[0]["customer"] == "cus_old" and billing.checkouts[0]["customer_email"] is None


def test_checkout_is_rate_limited(billing):
    _, token = new_member()
    c = web(token)
    codes = [c.post("/v1/billing/checkout", json={"plan": "standard", "interval": "month", **CONSENT}).status_code for _ in range(12)]
    assert codes[:10] == [200] * 10 and codes[10:] == [429, 429]


def test_existing_member_cannot_buy_a_second_subscription(billing):
    _, token = new_member(plan="standard")
    r = web(token).post("/v1/billing/checkout", json={"plan": "pro", "interval": "month", **CONSENT})
    assert r.status_code == 409 and billing.checkouts == []


# ---- return from Checkout: access starts at once ----

def test_success_stores_the_subscription_so_lessons_unlock_before_the_webhook(billing):
    tenant, token = new_member("buyer@example.com")
    billing.sessions["cs_1"] = {**PAID_SESSION, "client_reference_id": tenant}
    billing.subs["sub_123"] = stripe_sub("sub_123", "cus_123", tenant=tenant)
    c = web(token)
    assert c.get("/v1/academy/lessons/allowable-expenses").status_code == 402
    r = c.get("/v1/billing/success?session_id=cs_1")
    assert r.status_code == 303 and r.headers["location"] == ORIGIN + "/#/account?checkout=success"
    assert c.get("/v1/academy/lessons/allowable-expenses").status_code == 200
    assert stored(tenant).stripe_customer_id == "cus_123" and stored(tenant).plan == "standard"
    assert len(billing.mailer.sent) == 1 and billing.mailer.sent[0][0] == "member@example.com"


def test_success_for_someone_else_or_nobody_stores_nothing(billing):
    tenant, token = new_member("buyer@example.com")
    other, other_token = new_member("other@example.com")
    billing.sessions["cs_1"] = {**PAID_SESSION, "client_reference_id": tenant}
    billing.subs["sub_123"] = stripe_sub("sub_123", "cus_123", tenant=tenant)
    for who in (web(), web(other_token)):
        r = who.get("/v1/billing/success?session_id=cs_1")
        assert r.status_code == 303 and "/#/signin" in r.headers["location"]
    assert stored(tenant) is None and stored(other) is None


def test_success_only_accepts_paid_complete_subscription_sessions(billing):
    tenant, token = new_member()
    c = web(token)
    for bad in ({"status": "open"}, {"payment_status": "unpaid"}, {"mode": "payment"}, {"customer": None}, {"subscription": None}):
        billing.sessions["cs_1"] = {**PAID_SESSION, "client_reference_id": tenant, **bad}
        assert c.get("/v1/billing/success?session_id=cs_1").status_code == 400
    assert stored(tenant) is None


def test_failed_confirmation_email_still_lets_a_paying_customer_in(billing, caplog):
    tenant, token = new_member()
    billing.sessions["cs_2"] = {**PAID_SESSION, "client_reference_id": tenant}
    billing.subs["sub_123"] = stripe_sub("sub_123", "cus_123", tenant=tenant)

    def boom(*a): raise OSError("smtp down")
    billing.mailer.send = boom
    with caplog.at_level("ERROR", logger="doodoc.billing"):
        r = web(token).get("/v1/billing/success?session_id=cs_2")
    assert r.status_code == 303 and stored(tenant).status == "active"
    assert "consent confirmation email failed: OSError" in caplog.text and "member@example.com" not in caplog.text


# ---- entitlements follow the stored subscription ----

def sub_row(status="active", end_days=20, cancel=False, plan="standard"):
    return Subscription(tenant_id="t", stripe_customer_id="c", stripe_subscription_id="s", plan=plan, interval="month", status=status,
                        cancel_at_period_end=cancel, last_event_at=0, current_period_end=datetime.now(UTC) + timedelta(days=end_days))


@pytest.mark.parametrize("row,expected", [
    (None, "free"),
    (sub_row(), "standard"),
    (sub_row(plan="pro"), "pro"),
    (sub_row("trialing"), "standard"),
    (sub_row(cancel=True), "standard"),                    # cancelled: access continues to the end of the paid period
    (sub_row(cancel=True, end_days=-1), "free"),           # ... then locks, even if the closing webhook is late
    (sub_row("past_due"), "standard"),                     # failed payment: paid period still honoured
    (sub_row("past_due", end_days=-1), "free"),            # ... then locks
    (sub_row("canceled"), "free"),
    (sub_row("unpaid"), "free"),
    (sub_row("incomplete"), "free"),
    (sub_row("active", plan="platinum"), "free"),
])
def test_tier_is_derived_from_the_subscription(row, expected):
    assert tier_of(row) == expected


def test_every_lesson_opens_for_plus_and_pro_but_not_free(billing):
    from app.academy.lessons import LESSONS as ALL
    LESSONS = [x for x in ALL if x.get('track', 'core') == 'core']      # Tax-To-Grow articles are a separate, free library
    _, free = new_member("free@example.com")
    _, plus = new_member("plus@example.com", plan="standard")
    _, pro = new_member("pro@example.com", plan="pro")
    assert len(LESSONS) == 9
    locked_for_free = []
    for lesson in LESSONS:
        url = f"/v1/academy/lessons/{lesson['slug']}"
        assert web(plus).get(url).status_code == 200 and web(pro).get(url).status_code == 200
        if web(free).get(url).status_code == 402:
            locked_for_free.append(lesson["slug"])
    assert len(locked_for_free) == 7 and len(LESSONS) - len(locked_for_free) == 2       # 2 free lessons
    assert web().get("/v1/academy/lessons/allowable-expenses").status_code == 402       # visitors too
    r = web(free).get("/v1/academy/lessons/allowable-expenses")
    assert "blocks" not in r.text and r.json()["detail"]["tier_required"] == "standard"


def test_one_members_plan_never_unlocks_another_members_session(billing):
    _, plus = new_member("plus@example.com", plan="standard")
    _, free = new_member("free@example.com")
    assert web(plus).get("/v1/billing/status").json()["tier"] == "standard"
    assert web(free).get("/v1/billing/status").json()["tier"] == "free"
    forged = web("not-a-real-token")
    assert forged.get("/v1/billing/status").json() == {"enabled": True, "tier": "free", "signed_in": False}


def test_account_shows_plan_renewal_and_cancellation(billing):
    end = datetime(2027, 3, 1, tzinfo=UTC)
    tenant, token = new_member("plus@example.com", plan="standard", period_end=end)
    a = web(token).get("/v1/account").json()
    assert a["email"] == "plus@example.com" and a["tier"] == "standard" and a["invoices"] == {"saved": 0, "limit": 30}
    assert a["subscription"] == {"plan": "standard", "interval": "month", "status": "active", "current_period_end": "2027-03-01",
                                 "cancel_at_period_end": False, "access_until": None}
    _, t2 = new_member("ending@example.com", plan="pro", period_end=end, cancel_at_period_end=True)
    assert web(t2).get("/v1/account").json()["subscription"]["access_until"] == "2027-03-01"
    assert web().get("/v1/account").status_code == 401


def test_portal_needs_a_signed_in_member_with_a_customer(billing):
    assert web().post("/v1/billing/portal").status_code == 401
    _, none = new_member("new@example.com")
    assert web(none).post("/v1/billing/portal").status_code == 404
    _, paid = new_member("paid@example.com", plan="standard", customer="cus_777")
    r = web(paid).post("/v1/billing/portal")
    assert r.status_code == 200 and r.json()["url"].endswith("cus_777")


# ---- webhook ----

def test_webhook_rejects_a_bad_signature_and_changes_nothing(billing, caplog):
    tenant, _ = new_member()
    with caplog.at_level("WARNING", logger="doodoc.billing"):
        r = post_event("customer.subscription.created", event_sub(tenant=tenant), "evt_1", sig="forged")
    assert r.status_code == 400 and stored(tenant) is None and "signature check failed" in caplog.text


def test_checkout_completed_event_unlocks_the_workspace(billing):
    tenant, token = new_member()
    billing.subs["sub_9"] = stripe_sub("sub_9", "cus_9", plan="pro", tenant=tenant)
    obj = {"mode": "subscription", "client_reference_id": tenant, "customer": "cus_9", "subscription": "sub_9"}
    assert post_event("checkout.session.completed", obj, "evt_co").status_code == 200
    assert stored(tenant).plan == "pro" and web(token).get("/v1/billing/status").json()["tier"] == "pro"
    with open_session() as s:
        assert s.get(BillingCustomer, "cus_9").tenant_id == tenant


def test_a_replayed_or_duplicate_event_is_not_applied_twice(billing):
    tenant, _ = new_member()
    billing.subs["sub_9"] = stripe_sub("sub_9", "cus_9", tenant=tenant)
    obj = {"mode": "subscription", "client_reference_id": tenant, "customer": "cus_9", "subscription": "sub_9"}
    assert post_event("checkout.session.completed", obj, "evt_dup").status_code == 200
    billing.subs["sub_9"] = stripe_sub("sub_9", "cus_9", status="canceled", tenant=tenant)   # state moved on since
    assert post_event("checkout.session.completed", obj, "evt_dup").status_code == 200       # Stripe redelivers the old event
    assert stored(tenant).status == "active"                                                  # the replay changed nothing
    with open_session() as s:
        assert s.query(WebhookEvent).filter_by(event_id="evt_dup").count() == 1


def test_subscription_events_are_routed_by_the_tenant_we_put_on_them(billing):
    tenant, token = new_member()
    r = post_event("customer.subscription.created", event_sub("sub_5", "cus_5", tenant=tenant), "evt_a")
    assert r.status_code == 200 and stored(tenant).stripe_subscription_id == "sub_5"
    with open_session() as s:
        assert s.get(BillingCustomer, "cus_5").tenant_id == tenant
    # later events carry no metadata of ours on some objects: the customer id finds the workspace
    post_event("customer.subscription.updated", event_sub("sub_5", "cus_5", cancel=True), "evt_b")
    assert stored(tenant).cancel_at_period_end is True


def test_cancelled_subscription_keeps_access_to_period_end_then_locks(billing):
    tenant, token = new_member()
    end = datetime.now(UTC) + timedelta(days=10)
    post_event("customer.subscription.created", event_sub("sub_5", "cus_5", end=end, tenant=tenant), "evt_1")
    post_event("customer.subscription.updated", event_sub("sub_5", "cus_5", end=end, cancel=True), "evt_2", previous={"cancel_at_period_end": False})
    c = web(token)
    assert c.get("/v1/academy/lessons/allowable-expenses").status_code == 200     # access continues to the end of the paid period
    assert c.get("/v1/account").json()["subscription"]["access_until"] == end.date().isoformat()
    post_event("customer.subscription.deleted", event_sub("sub_5", "cus_5", status="canceled", end=end, cancel=True), "evt_3")
    assert c.get("/v1/academy/lessons/allowable-expenses").status_code == 402     # Stripe closed it at period end


def test_failed_payment_keeps_paid_period_then_locks(billing):
    tenant, token = new_member()
    end = datetime.now(UTC) + timedelta(days=10)
    post_event("customer.subscription.created", event_sub("sub_5", "cus_5", end=end, tenant=tenant), "evt_1")
    billing.subs["sub_5"] = stripe_sub("sub_5", "cus_5", status="past_due", end=end, tenant=tenant)
    inv = {"customer": "cus_5", "subscription": "sub_5"}
    assert post_event("invoice.payment_failed", inv, "evt_2").status_code == 200
    assert stored(tenant).status == "past_due"
    assert web(token).get("/v1/academy/lessons/allowable-expenses").status_code == 200       # inside the paid period
    # time passes beyond the period with the payment still failing
    with open_session() as s:
        set_tenant(s, tenant)
        s.get(Subscription, tenant).current_period_end = datetime.now(UTC) - timedelta(minutes=1)
        s.commit()
    assert web(token).get("/v1/academy/lessons/allowable-expenses").status_code == 402


def test_invoice_paid_restores_a_past_due_subscription(billing):
    tenant, token = new_member(plan="standard", status="past_due", customer="cus_5")
    billing.subs["sub_x"] = stripe_sub("sub_x", "cus_5", status="active")
    with open_session() as s:
        set_tenant(s, tenant)
        s.get(Subscription, tenant).stripe_subscription_id = "sub_x"
        s.commit()
    assert post_event("invoice.paid", {"customer": "cus_5", "subscription": "sub_x", "billing_reason": "subscription_cycle"}, "evt_p").status_code == 200
    assert stored(tenant).status == "active"


def test_an_older_event_cannot_overwrite_newer_state(billing):
    tenant, _ = new_member()
    now = int(datetime.now(UTC).timestamp())
    post_event("customer.subscription.created", event_sub("sub_5", "cus_5", tenant=tenant), "evt_new", created=now)
    post_event("customer.subscription.deleted", event_sub("sub_5", "cus_5", status="canceled"), "evt_old", created=now - 3600)
    assert stored(tenant).status == "active"


def test_only_our_own_prices_are_stored(billing):
    tenant, _ = new_member()
    r = post_event("customer.subscription.created", event_sub("sub_5", "cus_5", price="price_someone_elses", tenant=tenant), "evt_x")
    assert r.status_code == 200 and stored(tenant) is None


def test_an_event_for_an_unknown_workspace_is_dropped_without_error(billing, caplog):
    with caplog.at_level("ERROR", logger="doodoc.billing"):
        r = post_event("customer.subscription.created", event_sub("sub_5", "cus_nobody", tenant="no-such-tenant"), "evt_u")
    assert r.status_code == 200 and "could not be routed" in caplog.text


def test_one_customer_cannot_be_attached_to_two_workspaces(billing):
    a, _ = new_member("a@example.com")
    b, _ = new_member("b@example.com")
    post_event("customer.subscription.created", event_sub("sub_1", "cus_shared", tenant=a), "evt_1")
    r = post_event("customer.subscription.created", event_sub("sub_2", "cus_shared", tenant=b), "evt_2")
    assert stored(b) is None and r.status_code == 200


class StripeLike:
    """Mimics the real Stripe SDK event objects: item access only, no dict methods such as .get()."""
    def __init__(self, data):
        self._d = data

    def __getitem__(self, k):
        v = self._d[k]
        return StripeLike(v) if isinstance(v, dict) else v


@pytest.mark.parametrize("obj", [{"customer": "cus_123"}, {}])
def test_webhook_accepts_sdk_style_event_objects(billing, monkeypatch, obj):
    """Regression: a real Stripe event made the webhook return 500 because the handler called obj.get()."""
    monkeypatch.setattr(billing, "verify_event", lambda payload, sig: StripeLike(
        {"id": "evt_sdk", "type": "customer.subscription.deleted", "created": 1, "data": {"object": obj}}), raising=False)
    assert web().post("/v1/webhooks/stripe", content=b"{}", headers={"stripe-signature": "x"}).status_code == 200


def test_smtp_mailer_uses_starttls_and_login(monkeypatch):
    from app.billing import mailer
    log = []

    class FakeSMTP:
        def __init__(self, host, port, timeout): log.append(("connect", host, port, timeout))
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def starttls(self, context): log.append(("starttls",))
        def login(self, u, p): log.append(("login", u))
        def send_message(self, msg): log.append(("send", msg["To"], msg["Subject"], msg["From"]))
    monkeypatch.setattr(mailer.smtplib, "SMTP", FakeSMTP)
    for k, v in {"SMTP_HOST": "smtp.example", "SMTP_USER": "u", "SMTP_PASSWORD": "p", "SMTP_FROM": "DooDoc <no-reply@doodoc.test>"}.items():
        monkeypatch.setenv(k, v)
    mailer.load_mailer().send("member@example.com", "Hi", "body")
    assert [x[0] for x in log] == ["connect", "starttls", "login", "send"] and log[0][2] == 587
    monkeypatch.delenv("SMTP_HOST")
    assert mailer.load_mailer() is None
