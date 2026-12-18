import json

import pytest
from fastapi.testclient import TestClient

from app import membership
from app.billing import cookie
from app.billing.api import limiter
from app.main import app

SECRET = "s" * 40
PRICES = {"standard:month": "price_sm", "standard:year": "price_sy", "pro:month": "price_pm", "pro:year": "price_py"}


class FakeGateway:
    def __init__(self, s):
        self.s = s
        self.tier = "standard"
        self.checkouts = []
        self.session = {"status": "complete", "payment_status": "paid", "customer": "cus_123", "mode": "subscription"}
        self.valid_sig = "good"
        self.calls = 0

    def create_checkout(self, price_id, success_url, cancel_url):
        self.checkouts.append((price_id, success_url, cancel_url))
        return "https://checkout.stripe.test/c/abc"

    def get_checkout(self, session_id):
        return self.session

    def tier_for(self, customer_id):
        self.calls += 1
        if self.tier == "boom":
            raise RuntimeError("stripe down")
        return self.tier

    def portal_url(self, customer_id, return_url):
        return f"https://billing.stripe.test/p/{customer_id}"

    def verify_event(self, payload, signature):
        if signature != self.valid_sig:
            raise ValueError("bad signature")
        return json.loads(payload)


@pytest.fixture()
def billing(monkeypatch):
    for k, v in {"STRIPE_SECRET_KEY": "sk_test_x", "STRIPE_WEBHOOK_SECRET": "whsec_x", "SESSION_SECRET": SECRET,
                 "STRIPE_PRICES": json.dumps(PRICES), "PUBLIC_BASE_URL": "https://doodoc.test"}.items():
        monkeypatch.setenv(k, v)
    membership.reset_for_tests()
    limiter.hits.clear()
    from app.billing.settings import load_settings
    gw = FakeGateway(load_settings())
    monkeypatch.setattr(membership, "get_gateway", lambda: gw)
    yield gw
    membership.reset_for_tests()


def member_client(customer="cus_123"):
    c = TestClient(app)
    c.cookies.set(cookie.COOKIE, cookie.make(SECRET, customer))
    return c


def test_billing_off_by_default_keeps_everything_locked(monkeypatch):
    for k in ("STRIPE_SECRET_KEY", "STRIPE_WEBHOOK_SECRET", "SESSION_SECRET", "STRIPE_PRICES", "PUBLIC_BASE_URL"):
        monkeypatch.delenv(k, raising=False)
    membership.reset_for_tests()
    c = TestClient(app)
    assert c.get("/v1/billing/status").json() == {"enabled": False, "tier": "free"}
    assert c.post("/v1/billing/checkout", json={"plan": "pro", "interval": "month"}).status_code == 503
    assert c.get("/v1/academy/lessons/allowable-expenses").status_code == 402


def test_short_session_secret_disables_billing(monkeypatch, billing):
    monkeypatch.setenv("SESSION_SECRET", "too-short")
    assert TestClient(app).get("/v1/billing/status").json()["enabled"] is False


def test_cookie_roundtrip_tamper_expiry():
    v = cookie.make(SECRET, "cus_9", now=1000)
    assert cookie.read(SECRET, v, now=1001) == "cus_9"
    assert cookie.read(SECRET, v.replace("cus_9", "cus_8"), now=1001) is None      # tampered
    assert cookie.read("x" * 40, v, now=1001) is None                              # wrong key
    assert cookie.read(SECRET, v, now=1000 + cookie.MAX_AGE + 1) is None           # expired
    assert cookie.read(SECRET, None) is None and cookie.read(SECRET, "garbage") is None


def test_checkout_uses_the_right_price(billing):
    c = TestClient(app)
    r = c.post("/v1/billing/checkout", json={"plan": "pro", "interval": "year"})
    assert r.status_code == 200 and r.json()["url"].startswith("https://checkout.stripe.test")
    price, ok_url, cancel = billing.checkouts[0]
    assert price == "price_py" and "{CHECKOUT_SESSION_ID}" in ok_url and ok_url.startswith("https://doodoc.test/")
    assert c.post("/v1/billing/checkout", json={"plan": "gold", "interval": "month"}).status_code == 422


def test_checkout_is_rate_limited(billing):
    c = TestClient(app)
    codes = [c.post("/v1/billing/checkout", json={"plan": "standard", "interval": "month"}).status_code for _ in range(12)]
    assert codes[:10] == [200] * 10 and codes[10:] == [429, 429]


def test_success_sets_secure_cookie_only_for_paid_complete_sessions(billing):
    c = TestClient(app, follow_redirects=False)
    r = c.get("/v1/billing/success?session_id=cs_1")
    assert r.status_code == 303 and r.headers["location"] == "https://doodoc.test/#/learn"
    set_cookie = r.headers["set-cookie"].lower()
    assert cookie.COOKIE in set_cookie and "httponly" in set_cookie and "secure" in set_cookie and "samesite=lax" in set_cookie
    for bad in ({"status": "open"}, {"payment_status": "unpaid"}, {"mode": "payment"}, {"customer": None}):
        billing.session = {**billing.session, **bad}
        r = c.get("/v1/billing/success?session_id=cs_1")
        assert r.status_code == 400 and "set-cookie" not in r.headers
        billing.session = {"status": "complete", "payment_status": "paid", "customer": "cus_123", "mode": "subscription"}


def test_membership_unlocks_by_tier(billing):
    c = member_client()
    assert c.get("/v1/academy/lessons/allowable-expenses").status_code == 200
    assert c.get("/v1/academy/lessons/making-tax-digital-itsa").status_code == 402
    billing.tier = "pro"
    membership.reset_for_tests()
    monkey = member_client()
    assert monkey.get("/v1/academy/lessons/making-tax-digital-itsa").status_code == 200


def test_cancelled_membership_locks_again_once_cache_expires(billing):
    c = member_client()
    assert c.get("/v1/academy/lessons/allowable-expenses").status_code == 200
    billing.tier = "free"
    membership.forget("cus_123")      # what the webhook does
    assert c.get("/v1/academy/lessons/allowable-expenses").status_code == 402


def test_forged_cookie_and_stripe_errors_fail_closed(billing):
    forged = TestClient(app)
    forged.cookies.set(cookie.COOKIE, cookie.make("z" * 40, "cus_123"))
    assert forged.get("/v1/academy/lessons/allowable-expenses").status_code == 402
    billing.tier = "boom"
    assert member_client().get("/v1/academy/lessons/allowable-expenses").status_code == 402


def test_tier_is_cached_between_requests(billing):
    c = member_client()
    for _ in range(3):
        c.get("/v1/academy/lessons/allowable-expenses")
    assert billing.calls == 1


def test_portal_needs_membership_cookie(billing):
    assert TestClient(app).post("/v1/billing/portal").status_code == 401
    r = member_client("cus_777").post("/v1/billing/portal")
    assert r.status_code == 200 and r.json()["url"].endswith("cus_777")


def test_webhook_checks_signature_and_clears_cache(billing):
    c = member_client()
    c.get("/v1/academy/lessons/allowable-expenses")
    body = json.dumps({"type": "customer.subscription.deleted", "data": {"object": {"customer": "cus_123"}}})
    assert c.post("/v1/webhooks/stripe", content=body, headers={"stripe-signature": "forged"}).status_code == 400
    billing.tier = "free"
    assert c.get("/v1/academy/lessons/allowable-expenses").status_code == 200       # still cached
    assert c.post("/v1/webhooks/stripe", content=body, headers={"stripe-signature": "good"}).status_code == 200
    assert c.get("/v1/academy/lessons/allowable-expenses").status_code == 402       # cache dropped
