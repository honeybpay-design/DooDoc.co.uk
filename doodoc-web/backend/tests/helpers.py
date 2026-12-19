"""Shared test scaffolding: a throwaway database, signed-in members, a fake Stripe and a fake mailer."""
import json
import os
import uuid
from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient

from app import db, membership
from app.accounts import sessions
from app.db import open_session, set_tenant
from app.models import BillingCustomer, Membership, Subscription, Tenant, User

SECRET = "s" * 40
PRICES = {"standard:month": "price_sm", "standard:year": "price_sy", "pro:month": "price_pm", "pro:year": "price_py"}
ORIGIN = "https://doodoc.test"
ENV = {"STRIPE_SECRET_KEY": "sk_test_x", "STRIPE_WEBHOOK_SECRET": "whsec_x", "SESSION_SECRET": SECRET,
       "STRIPE_PRICES": json.dumps(PRICES), "PUBLIC_ORIGIN": ORIGIN,
       "OIDC_AUTHORITY": "https://idp.test/tenant/v2.0", "OIDC_CLIENT_ID": "client-1", "OIDC_CLIENT_SECRET": "client-secret"}


def use_database(tmp_path, monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "local")
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 't.db'}")
    db.reset_engine()
    db.Base.metadata.create_all(db.get_engine())


def web(token: str | None = None) -> TestClient:
    """A browser: https (so Secure cookies are sent back), optionally already signed in."""
    c = TestClient(__import__("app.main", fromlist=["app"]).app, base_url="https://testserver", follow_redirects=False)
    if token:
        c.cookies.set(sessions.COOKIE, token)
    return c


def new_member(email="member@example.com", plan=None, status="active", customer=None, period_end=None,
               cancel_at_period_end=False, interval="month") -> tuple[str, str]:
    """A user with a personal workspace and a live session; optionally a stored subscription. Returns (tenant_id, session token)."""
    with open_session() as s:
        t = Tenant(id=str(uuid.uuid4()), name="Personal workspace")
        s.add(t)
        set_tenant(s, t.id)
        s.flush()
        u = User(external_subject=f"sub-{email}", email=email, default_tenant_id=t.id)
        s.add(u)
        s.flush()
        s.add(Membership(tenant_id=t.id, user_id=u.id, role="owner"))
        token = sessions.create(s, u.id, t.id)
        if plan:
            customer = customer or f"cus_{t.id[:8]}"
            s.add(BillingCustomer(stripe_customer_id=customer, tenant_id=t.id))
            s.add(Subscription(tenant_id=t.id, stripe_customer_id=customer, stripe_subscription_id=f"sub_{t.id[:8]}", plan=plan,
                               interval=interval, status=status, cancel_at_period_end=cancel_at_period_end, last_event_at=0,
                               current_period_end=period_end or datetime.now(UTC) + timedelta(days=20)))
        s.commit()
        return t.id, token


class FakeMailer:
    def __init__(self):
        self.sent = []

    def send(self, to, subject, body):
        self.sent.append((to, subject, body))


class FakeGateway:
    """Stands in for Stripe. `subs` maps a subscription id to the normalized subscription Stripe would return."""

    def __init__(self, s):
        self.s = s
        self.checkouts, self.subs, self.sessions, self.valid_sig = [], {}, {}, "good"
        self.emails = {"cus_123": "member@example.com"}
        self.cancelled, self.cancel_fails = [], False

    def create_checkout(self, price_id, success_url, cancel_url, interval="month", metadata=None, client_reference_id=None,
                        customer=None, customer_email=None):
        self.checkouts.append({"price": price_id, "success_url": success_url, "cancel_url": cancel_url, "interval": interval,
                               "metadata": metadata, "client_reference_id": client_reference_id, "customer": customer,
                               "customer_email": customer_email})
        return "https://checkout.stripe.test/c/abc"

    def amount_pence(self, price_id):
        return {"price_sm": 700, "price_sy": 7000, "price_pm": 1400, "price_py": 14000}[price_id]

    def customer_email(self, customer_id):
        return self.emails.get(customer_id)

    def get_checkout(self, session_id):
        return self.sessions[session_id]

    def get_subscription(self, sub_id):
        return dict(self.subs[sub_id])

    def cancel_subscription(self, sub_id):
        if self.cancel_fails:
            raise RuntimeError("stripe down")
        self.cancelled.append(sub_id)

    def portal_url(self, customer_id, return_url):
        return f"https://billing.stripe.test/p/{customer_id}"

    def verify_event(self, payload, signature):
        if signature != self.valid_sig:
            raise ValueError("bad signature")
        return json.loads(payload)


def stripe_sub(sub_id="sub_1", customer="cus_1", status="active", plan="standard", interval="month", end=None,
               cancel=False, tenant=None):
    return {"id": sub_id, "customer": customer, "status": status, "plan": plan, "interval": interval,
            "current_period_end": end or datetime.now(UTC) + timedelta(days=30), "cancel_at_period_end": cancel, "tenant_id": tenant}


def event_sub(sub_id="sub_1", customer="cus_1", status="active", price="price_sm", end=None, cancel=False, tenant=None, **extra):
    """The subscription object as it appears inside a webhook payload (JSON)."""
    return {"id": sub_id, "customer": customer, "status": status, "cancel_at_period_end": cancel,
            "current_period_end": int((end or datetime.now(UTC) + timedelta(days=30)).timestamp()),
            "items": {"data": [{"price": {"id": price}}]}, "metadata": {"tenant_id": tenant} if tenant else {}, **extra}


def clear_env(monkeypatch):
    for k in list(ENV) + ["PUBLIC_BASE_URL", "SMTP_HOST", "SMTP_FROM"]:
        monkeypatch.delenv(k, raising=False)
    membership.reset_for_tests()
    os.environ.pop("ORIGIN_SECRET", None)
