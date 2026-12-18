import json

import pytest
from fastapi.testclient import TestClient

from app import membership
from app.billing import cookie
from app.billing.api import limiter
from app.main import app

SECRET = "s" * 40
PRICES = {"standard:month": "price_sm", "standard:year": "price_sy", "pro:month": "price_pm", "pro:year": "price_py"}


PAID_SESSION = {"status": "complete", "payment_status": "paid", "customer": "cus_123", "mode": "subscription",
                "email": "member@example.com",
                "metadata": {"plan": "standard", "interval": "month", "immediate_access_consent_at": "2026-12-18 10:00 UTC"}}


class FakeMailer:
    def __init__(self):
        self.sent = []

    def send(self, to, subject, body):
        self.sent.append((to, subject, body))


class FakeGateway:
    def __init__(self, s):
        self.s = s
        self.tier = "standard"
        self.checkouts = []
        self.session = dict(PAID_SESSION)
        self.valid_sig = "good"
        self.calls = 0

    def create_checkout(self, price_id, success_url, cancel_url, interval="month", metadata=None):
        self.checkouts.append((price_id, success_url, cancel_url))
        self.metadata = metadata
        self.interval = interval
        return "https://checkout.stripe.test/c/abc"

    def amount_pence(self, price_id):
        return {"price_sm": 700, "price_sy": 7000, "price_pm": 1400, "price_py": 14000}[price_id]

    emails = {"cus_123": "member@example.com"}

    def customer_email(self, customer_id):
        return self.emails.get(customer_id)

    def get_checkout(self, session_id):
        return self.session

    members_by_email = {"member@example.com": "cus_123"}

    def active_customer_for_email(self, email):
        return self.members_by_email.get(email.lower())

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
    from app.billing import api
    gw.mailer = FakeMailer()
    monkeypatch.setattr(api, "load_mailer", lambda: gw.mailer)   # membership only opens when email works
    api._confirmed.clear()
    api._events_done.clear()
    yield gw
    membership.reset_for_tests()


CONSENT = {"consent_immediate_access": True, "legal_version": "1.0 (18 December 2026)"}


def member_client(customer="cus_123"):
    c = TestClient(app)
    c.cookies.set(cookie.COOKIE, cookie.make(SECRET, customer))
    return c


def test_billing_off_by_default_keeps_everything_locked(monkeypatch):
    for k in ("STRIPE_SECRET_KEY", "STRIPE_WEBHOOK_SECRET", "SESSION_SECRET", "STRIPE_PRICES", "PUBLIC_BASE_URL"):
        monkeypatch.delenv(k, raising=False)
    membership.reset_for_tests()
    c = TestClient(app)
    assert c.get("/v1/billing/status").json() == {"enabled": False, "tier": "free", "restore": False}
    assert c.post("/v1/billing/checkout", json={"plan": "pro", "interval": "month", **CONSENT}).status_code == 503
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
    r = c.post("/v1/billing/checkout", json={"plan": "pro", "interval": "year", **CONSENT})
    assert r.status_code == 200 and r.json()["url"].startswith("https://checkout.stripe.test")
    price, ok_url, cancel = billing.checkouts[0]
    assert price == "price_py" and "{CHECKOUT_SESSION_ID}" in ok_url and ok_url.startswith("https://doodoc.test/")
    assert c.post("/v1/billing/checkout", json={"plan": "gold", "interval": "month", **CONSENT}).status_code == 422


def test_checkout_is_rate_limited(billing):
    c = TestClient(app)
    codes = [c.post("/v1/billing/checkout", json={"plan": "standard", "interval": "month", **CONSENT}).status_code for _ in range(12)]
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
        billing.session = dict(PAID_SESSION)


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
    monkeypatch.setattr(billing, "verify_event",
                        lambda payload, sig: StripeLike({"type": "customer.subscription.deleted", "data": {"object": obj}}), raising=False)
    c = member_client()
    assert c.post("/v1/webhooks/stripe", content=b"{}", headers={"stripe-signature": "x"}).status_code == 200


# ---- restore by emailed sign-in link ----
@pytest.fixture()
def mail(monkeypatch, billing):
    from app.billing import api
    api._restore_sent.clear()
    return billing.mailer


def link_token(mail):
    import re
    from urllib.parse import unquote
    return unquote(re.search(r"token=([^\s]+)", mail.sent[-1][2]).group(1))


def test_restore_answer_is_identical_for_members_and_strangers(billing, mail):
    c = TestClient(app)
    a = c.post("/v1/billing/restore", json={"email": "member@example.com"})
    b = c.post("/v1/billing/restore", json={"email": "stranger@example.com"})
    assert a.status_code == b.status_code == 202 and a.json() == b.json()
    assert [m[0] for m in mail.sent] == ["member@example.com"]          # only the real member gets an email


def test_restore_link_signs_the_member_in(billing, mail):
    c = TestClient(app)
    c.post("/v1/billing/restore", json={"email": "Member@Example.com"})
    token = link_token(mail)
    assert mail.sent[0][2].count("https://doodoc.test/v1/billing/restore/confirm?token=") == 1
    r = c.get("/v1/billing/restore/confirm", params={"token": token}, follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "https://doodoc.test/#/learn"
    set_cookie = r.headers["set-cookie"]
    assert "doodoc_member=" in set_cookie and "HttpOnly" in set_cookie and "Secure" in set_cookie
    value = set_cookie.split("doodoc_member=")[1].split(";")[0]
    assert cookie.read(SECRET, value) == "cus_123"


def test_restore_is_limited_to_one_email_per_address_per_window(billing, mail):
    c = TestClient(app)
    for _ in range(3):
        assert c.post("/v1/billing/restore", json={"email": "member@example.com"}).status_code == 202
    assert len(mail.sent) == 1


def test_restore_rejects_bad_input_and_header_injection(billing, mail):
    c = TestClient(app)
    for bad in ("not-an-email", "a@b", "x@example.com\nBcc: evil@example.com", "", "a b@example.com"):
        assert c.post("/v1/billing/restore", json={"email": bad}).status_code == 422, bad
    assert mail.sent == []


def test_restore_is_off_without_a_mailer(billing, monkeypatch):
    from app.billing import api
    monkeypatch.setattr(api, "load_mailer", lambda: None)
    c = TestClient(app)
    assert c.post("/v1/billing/restore", json={"email": "member@example.com"}).status_code == 503
    assert c.get("/v1/billing/status").json() == {"enabled": False, "tier": "free", "restore": False}   # no email, no membership


def test_status_reports_restore_when_email_is_configured(billing, mail):
    assert TestClient(app).get("/v1/billing/status").json()["restore"] is True


def test_bad_expired_and_cross_purpose_tokens_are_refused(billing, mail):
    c = TestClient(app)
    good = cookie.make_restore(SECRET, "cus_123")
    assert c.get("/v1/billing/restore/confirm", params={"token": good + "x"}).status_code == 400          # forged
    assert c.get("/v1/billing/restore/confirm", params={"token": cookie.make_restore("w" * 40, "cus_123")}).status_code == 400
    assert c.get("/v1/billing/restore/confirm", params={"token": cookie.make_restore(SECRET, "cus_123", now=0)}).status_code == 400
    assert c.get("/v1/billing/restore/confirm", params={"token": cookie.make(SECRET, "cus_123")}).status_code == 400   # member cookie is not a link token
    assert cookie.read(SECRET, good) is None                                                                 # and a link token is not a cookie
    assert c.get("/v1/billing/restore/confirm", params={"token": good}, follow_redirects=False).status_code == 303


def test_link_for_a_cancelled_member_does_not_sign_in(billing, mail):
    billing.tier = "free"
    c = TestClient(app)
    r = c.get("/v1/billing/restore/confirm", params={"token": cookie.make_restore(SECRET, "cus_123")}, follow_redirects=False)
    assert r.status_code == 400 and "set-cookie" not in r.headers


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


# ---- hardening: sliding cookie, Stripe failure handling, duplicate purchase, logging ----

def test_cookie_lasts_90_days_and_reports_when_it_is_due_for_renewal():
    assert cookie.MAX_AGE == 90 * 24 * 3600
    v = cookie.make(SECRET, "cus_9", now=1000)
    cust, exp = cookie.read_with_expiry(SECRET, v, now=1001)
    assert cust == "cus_9" and exp == 1000 + cookie.MAX_AGE
    assert not cookie.needs_refresh(exp, now=1000 + 3600)                       # an hour old: leave it
    assert cookie.needs_refresh(exp, now=1000 + cookie.REFRESH_AFTER + 1)       # over a day old: renew


def test_active_members_get_a_fresh_cookie_but_only_when_it_is_getting_old(billing):
    old = TestClient(app)
    old.cookies.set(cookie.COOKIE, cookie.make(SECRET, "cus_123", now=__import__("time").time() - 10 * 24 * 3600))
    r = old.get("/v1/billing/status")
    assert r.json()["tier"] == "standard" and f"{cookie.COOKIE}=" in r.headers["set-cookie"]
    assert cookie.read(SECRET, r.headers["set-cookie"].split("=", 1)[1].split(";")[0]) == "cus_123"
    assert "set-cookie" not in member_client().get("/v1/billing/status").headers   # brand new cookie: no churn


def test_no_cookie_is_issued_to_non_members(billing):
    billing.tier = "free"
    old = TestClient(app)
    old.cookies.set(cookie.COOKIE, cookie.make(SECRET, "cus_123", now=__import__("time").time() - 10 * 24 * 3600))
    assert "set-cookie" not in old.get("/v1/billing/status").headers


def test_stripe_outage_is_not_hammered(billing):
    billing.tier = "boom"
    c = member_client()
    for _ in range(5):
        assert c.get("/v1/billing/status").json()["tier"] == "free"
    assert billing.calls == 1          # breaker open after the first failure: no more calls to Stripe


def test_stripe_outage_does_not_lock_out_a_member_we_confirmed_recently(billing, monkeypatch):
    clock = [1000.0]
    monkeypatch.setattr(membership.time, "monotonic", lambda: clock[0])
    c = member_client()
    assert c.get("/v1/billing/status").json()["tier"] == "standard"
    billing.tier = "boom"
    clock[0] += membership.TTL + 1                                                # cache expired, Stripe now failing
    assert c.get("/v1/billing/status").json()["tier"] == "standard"               # stale-if-error
    clock[0] += membership.STALE_MAX                                              # too long ago to trust
    clock[0] += membership.BACKOFF + 1
    assert c.get("/v1/billing/status").json()["tier"] == "free"


def test_webhook_cancellation_beats_stale_tier(billing, monkeypatch):
    clock = [1000.0]
    monkeypatch.setattr(membership.time, "monotonic", lambda: clock[0])
    c = member_client()
    assert c.get("/v1/billing/status").json()["tier"] == "standard"
    billing.tier = "boom"
    membership.forget("cus_123")                                                  # what the webhook does
    clock[0] += membership.TTL + 1
    assert c.get("/v1/billing/status").json()["tier"] == "free"


def test_stripe_failure_is_logged_without_customer_details(billing, caplog):
    billing.tier = "boom"
    with caplog.at_level("WARNING", logger="doodoc.membership"):
        member_client().get("/v1/billing/status")
    assert "Stripe tier lookup failed (RuntimeError)" in caplog.text and "cus_123" not in caplog.text


def test_existing_member_cannot_buy_a_second_subscription(billing):
    r = member_client().post("/v1/billing/checkout", json={"plan": "pro", "interval": "month", **CONSENT})
    assert r.status_code == 409 and billing.checkouts == []
    billing.tier = "free"
    membership.reset_for_tests()
    assert member_client().post("/v1/billing/checkout", json={"plan": "pro", "interval": "month", **CONSENT}).status_code == 200


def test_bad_webhook_signature_is_logged(billing, caplog):
    with caplog.at_level("WARNING", logger="doodoc.billing"):
        r = TestClient(app).post("/v1/webhooks/stripe", content=b"{}", headers={"stripe-signature": "nope"})
    assert r.status_code == 400 and "signature check failed" in caplog.text


def test_failed_restore_email_is_logged_without_the_address(billing, mail, caplog):
    def boom(*a, **k): raise OSError("smtp down")
    mail.send = boom
    with caplog.at_level("WARNING", logger="doodoc.billing"):
        TestClient(app).post("/v1/billing/restore", json={"email": "member@example.com"})
    assert "restore email failed: OSError" in caplog.text and "member@example.com" not in caplog.text


def test_stripe_client_has_short_timeout_and_a_retry():
    from app.billing.gateway import StripeGateway
    from app.billing.settings import BillingSettings
    gw = StripeGateway(BillingSettings("sk_test_x", "whsec_x", SECRET, PRICES, "https://doodoc.test", ""))
    req = gw.client._requestor
    assert req._client._timeout <= 5 and req._options.max_network_retries == 1


def test_signout_expires_the_cookie_with_the_same_flags_it_was_set_with(billing):
    c = member_client()
    assert c.get("/v1/billing/status").json()["tier"] == "standard"
    r = c.post("/v1/billing/signout")
    assert r.status_code == 204
    header = r.headers["set-cookie"]
    # A browser only deletes a cookie when name, path and flags match the one it holds.
    assert header.startswith('doodoc_member=""') and "Max-Age=0" in header and "Path=/" in header
    assert "HttpOnly" in header and "Secure" in header and "SameSite=lax" in header


def test_signout_needs_no_billing_setup(monkeypatch):
    for k in ("STRIPE_SECRET_KEY", "STRIPE_WEBHOOK_SECRET", "SESSION_SECRET", "STRIPE_PRICES"):
        monkeypatch.delenv(k, raising=False)
    assert TestClient(app).post("/v1/billing/signout").status_code == 204
