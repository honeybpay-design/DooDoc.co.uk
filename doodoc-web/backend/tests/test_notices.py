"""UK subscription rules: consent, confirmation, reminders, cooling-off and end-of-contract notices."""
import json
import re
import time
from datetime import UTC, date, datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.billing import notices, reminders
from app.main import app
from tests.test_billing import CONSENT, PAID_SESSION, billing, member_client  # noqa: F401  (fixtures)

FRONTEND = Path(__file__).resolve().parents[2] / "frontend" / "src"
DAY = 24 * 3600


def ts(d: date) -> int:
    return int(datetime(d.year, d.month, d.day, 12, tzinfo=UTC).timestamp())


# ---- consent at checkout ----

def test_checkout_refuses_without_the_separate_immediate_access_consent(billing):
    c = TestClient(app)
    for body in ({"plan": "standard", "interval": "month"}, {"plan": "standard", "interval": "month", "consent_immediate_access": False}):
        assert c.post("/v1/billing/checkout", json=body).status_code == 400
    assert billing.checkouts == []


def test_checkout_records_the_consent_and_the_terms_version(billing):
    assert TestClient(app).post("/v1/billing/checkout", json={"plan": "pro", "interval": "year", **CONSENT}).status_code == 200
    md = billing.metadata
    assert md["plan"] == "pro" and md["interval"] == "year" and md["legal_version"] == notices.LEGAL_VERSION
    assert re.fullmatch(r"\d{4}-\d\d-\d\d \d\d:\d\d UTC", md["immediate_access_consent_at"])
    assert billing.interval == "year"


def test_membership_does_not_open_without_working_email(billing, monkeypatch):
    from app.billing import api
    monkeypatch.setattr(api, "load_mailer", lambda: None)
    c = TestClient(app)
    assert c.get("/v1/billing/status").json()["enabled"] is False
    assert c.post("/v1/billing/checkout", json={"plan": "standard", "interval": "month", **CONSENT}).status_code == 503


def test_stripe_checkout_session_carries_consent_terms_and_renewal_wording():
    from app.billing.gateway import StripeGateway
    from app.billing.settings import BillingSettings
    seen = {}

    class Sessions:
        def create(self, params):
            seen.update(params)
            return type("S", (), {"url": "https://checkout.stripe.test/x"})()
    gw = StripeGateway(BillingSettings("sk_test_x", "whsec_x", "s" * 40, {"standard:month": "price_sm"},
                                       "https://doodoc.test", "https://doodoc.test/#/terms"))
    gw.client = type("C", (), {"checkout": type("K", (), {"sessions": Sessions()})()})()
    gw.create_checkout("price_sm", "https://ok", "https://no", interval="month", metadata={"plan": "standard"})
    assert seen["metadata"] == seen["subscription_data"]["metadata"] == {"plan": "standard"}
    assert seen["consent_collection"] == {"terms_of_service": "required"}
    assert "renews automatically every month" in seen["custom_text"]["submit"]["message"]
    assert "doodoc.test/#/refunds" in seen["custom_text"]["terms_of_service_acceptance"]["message"]


# ---- confirmation email after payment ----

def test_paid_customer_gets_confirmation_of_consent_once(billing):
    c = TestClient(app, follow_redirects=False)
    assert c.get("/v1/billing/success?session_id=cs_1").status_code == 303
    assert c.get("/v1/billing/success?session_id=cs_1").status_code == 303         # page refreshed
    assert len(billing.mailer.sent) == 1
    to, subject, body = billing.mailer.sent[0]
    assert to == "member@example.com" and "confirmation" in subject
    for needle in ("start your DooDoc Standard membership straight away", "you lose your 14-day right to cancel",
                   "2026-12-18 10:00 UTC", "renews automatically", "no minimum period", "Manage or cancel your membership"):
        assert needle in body, needle


def test_failed_confirmation_email_still_lets_a_paying_customer_in_and_is_logged(billing, caplog):
    def boom(*a): raise OSError("smtp down")
    billing.mailer.send = boom
    with caplog.at_level("ERROR", logger="doodoc.billing"):
        r = TestClient(app, follow_redirects=False).get("/v1/billing/success?session_id=cs_2")
    assert r.status_code == 303 and "doodoc_member=" in r.headers["set-cookie"]
    assert "consent confirmation email failed: OSError" in caplog.text and "member@example.com" not in caplog.text


# ---- webhook notices ----

def post_event(billing, event_id, typ, obj, previous=None):
    event = {"id": event_id, "type": typ, "data": {"object": obj, **({"previous_attributes": previous} if previous is not None else {})}}
    r = TestClient(app).post("/v1/webhooks/stripe", content=json.dumps(event), headers={"stripe-signature": "good"})
    assert r.status_code == 200
    return billing.mailer.sent


def sub_obj(price, cancel, end=None, **extra):
    return {"customer": "cus_123", "cancel_at_period_end": cancel, "current_period_end": ts(end or date(2027, 3, 1)),
            "items": {"data": [{"price": {"id": price}}]}, **extra}


def test_ending_a_membership_online_sends_the_end_of_contract_notice(billing):
    sent = post_event(billing, "evt_1", "customer.subscription.updated", sub_obj("price_sm", True, date(2027, 3, 1)),
                      previous={"cancel_at_period_end": False})
    assert len(sent) == 1
    to, subject, body = sent[0]
    assert to == "member@example.com" and "will end on 1 March 2027" in subject
    assert "keep access" in body and "1 March 2027" in body


def test_no_end_notice_for_other_subscription_changes_or_repeat_deliveries(billing):
    assert post_event(billing, "evt_a", "customer.subscription.updated", sub_obj("price_sm", False), previous={"status": "x"}) == []
    assert post_event(billing, "evt_b", "customer.subscription.updated", sub_obj("price_sm", True), previous={"cancel_at_period_end": True}) == []
    first = post_event(billing, "evt_c", "customer.subscription.updated", sub_obj("price_sm", True), previous={"cancel_at_period_end": False})
    again = post_event(billing, "evt_c", "customer.subscription.updated", sub_obj("price_sm", True), previous={"cancel_at_period_end": False})
    assert len(first) == len(again) == 1          # Stripe delivering the same event twice does not email twice


def test_immediate_cancellation_gets_a_notice_but_the_end_of_a_period_does_not(billing):
    gone = sub_obj("price_sm", False, cancellation_details={"reason": "cancellation_requested"})
    assert len(post_event(billing, "evt_d", "customer.subscription.deleted", gone)) == 1
    billing.mailer.sent.clear()
    at_end = sub_obj("price_sm", True, cancellation_details={"reason": "cancellation_requested"})
    assert post_event(billing, "evt_e", "customer.subscription.deleted", at_end) == []
    failed = sub_obj("price_sm", False, cancellation_details={"reason": "payment_failed"})
    assert post_event(billing, "evt_f", "customer.subscription.deleted", failed) == []


def invoice(price, reason, amount=7000):
    return {"customer": "cus_123", "customer_email": "member@example.com", "billing_reason": reason, "amount_paid": amount,
            "lines": {"data": [{"price": {"id": price}}]}}


def test_yearly_renewal_sends_the_cooling_off_notice_and_nothing_else_does(billing):
    sent = post_event(billing, "evt_g", "invoice.paid", invoice("price_sy", "subscription_cycle"))
    assert len(sent) == 1 and "14-day right to cancel" in sent[0][2]
    assert "£70" in sent[0][2]
    billing.mailer.sent.clear()
    assert post_event(billing, "evt_h", "invoice.paid", invoice("price_sm", "subscription_cycle", 700)) == []     # monthly
    assert post_event(billing, "evt_i", "invoice.paid", invoice("price_sy", "subscription_create")) == []         # first payment


def test_yearly_renewal_is_recognised_in_the_newer_invoice_line_format(billing):
    inv = {**invoice("x", "subscription_cycle"), "lines": {"data": [{"pricing": {"price_details": {"price": "price_sy"}}}]}}
    assert len(post_event(billing, "evt_k", "invoice.paid", inv)) == 1


def test_a_failing_notice_never_makes_the_webhook_fail(billing, caplog):
    def boom(*a): raise OSError("smtp down")
    billing.mailer.send = boom
    with caplog.at_level("ERROR", logger="doodoc.billing"):
        post_event(billing, "evt_j", "invoice.paid", invoice("price_sy", "subscription_cycle"))
    assert "cooling-off notice email failed: OSError" in caplog.text


# ---- reminder schedule ----

def sub(interval="month", start=date(2027, 1, 1), renewal=date(2027, 7, 1), **over):
    return {"id": "sub_1", "customer": "cus_123", "plan": "standard", "interval": interval,
            "amount_pence": 700 if interval == "month" else 7000, "period_end": ts(renewal), "start": ts(start),
            "cancel_at_period_end": False, "previous_pence": None, "metadata": {}, **over}


def test_monthly_plans_are_reminded_before_every_sixth_renewal_only():
    start = date(2027, 1, 1)
    # renewals: 1 Feb (1st), ... 1 Jul (6th) -> reminder; 1 Aug (7th) -> none; 1 Jan 2028 (12th) -> reminder
    assert reminders.due_stages(sub(start=start, renewal=date(2027, 7, 1)), date(2027, 6, 20)) == ["late"]
    assert reminders.due_stages(sub(start=start, renewal=date(2027, 2, 1)), date(2027, 1, 20)) == []
    assert reminders.due_stages(sub(start=start, renewal=date(2027, 8, 1)), date(2027, 7, 20)) == []
    assert reminders.due_stages(sub(start=start, renewal=date(2028, 1, 1)), date(2027, 12, 20)) == ["late"]


def test_monthly_reminder_window_is_7_to_14_days_before():
    s = sub(renewal=date(2027, 7, 1))
    days = {n: reminders.due_stages(s, date(2027, 7, 1) - __import__("datetime").timedelta(days=n)) for n in (15, 14, 8, 7, 6, 0)}
    assert days == {15: [], 14: ["late"], 8: ["late"], 7: ["late"], 6: [], 0: []}


def test_month_end_anchoring_does_not_confuse_the_six_month_count():
    s = sub(start=date(2027, 1, 31), renewal=date(2027, 7, 31))
    assert reminders.due_stages(s, date(2027, 7, 20)) == ["late"]
    assert reminders.due_stages(sub(start=date(2027, 1, 31), renewal=date(2027, 2, 28)), date(2027, 2, 18)) == []


def test_yearly_plans_get_two_reminders():
    s = sub("year", start=date(2027, 3, 10), renewal=date(2028, 3, 10))
    from datetime import timedelta
    assert reminders.due_stages(s, date(2028, 3, 10) - timedelta(days=45)) == ["early"]
    assert reminders.due_stages(s, date(2028, 3, 10) - timedelta(days=31)) == ["early"]
    assert reminders.due_stages(s, date(2028, 3, 10) - timedelta(days=30)) == []
    assert reminders.due_stages(s, date(2028, 3, 10) - timedelta(days=14)) == ["late"]
    assert reminders.due_stages(s, date(2028, 3, 10) - timedelta(days=7)) == ["late"]
    assert reminders.due_stages(s, date(2028, 3, 10) - timedelta(days=46)) == []


def test_no_reminder_when_the_membership_is_ending_or_one_was_already_sent():
    s = sub(renewal=date(2027, 7, 1))
    assert reminders.due_stages({**s, "cancel_at_period_end": True}, date(2027, 6, 20)) == []
    assert reminders.due_stages({**s, "metadata": {"reminder_late": str(s["period_end"])}}, date(2027, 6, 20)) == []
    assert reminders.due_stages({**s, "metadata": {"reminder_late": "12345"}}, date(2027, 6, 20)) == ["late"]  # an older renewal's


class FakeBilling:
    def __init__(self, subs):
        self.subs, self.emails, self.marked = subs, {"cus_123": "member@example.com"}, []
        self.s = type("S", (), {"base_url": "https://doodoc.test"})()

    def active_subscriptions(self):
        return iter(self.subs)

    def customer_email(self, c):
        return self.emails.get(c)

    def mark_reminded(self, sub_id, key, value):
        self.marked.append((sub_id, key, value))
        next(s for s in self.subs if s["id"] == sub_id)["metadata"][key] = value


def test_run_once_sends_each_reminder_once_and_records_it():
    gw, mail = FakeBilling([sub(renewal=date(2027, 7, 1))]), type("M", (), {"sent": [], "send": lambda self, *a: self.sent.append(a)})()
    assert reminders.run_once(gw, mail, today=date(2027, 6, 20)) == {"checked": 1, "sent": 1, "failed": 0}
    assert reminders.run_once(gw, mail, today=date(2027, 6, 21)) == {"checked": 1, "sent": 0, "failed": 0}     # next day: already done
    assert len(mail.sent) == 1 and gw.marked[0][1] == "reminder_late"
    assert "renews on 1 July 2027" in mail.sent[0][1] or "renews on 1 July 2027" in mail.sent[0][2]


def test_run_once_dry_run_sends_and_records_nothing():
    gw, mail = FakeBilling([sub(renewal=date(2027, 7, 1))]), type("M", (), {"sent": [], "send": lambda self, *a: self.sent.append(a)})()
    assert reminders.run_once(gw, mail, today=date(2027, 6, 20), dry_run=True)["sent"] == 1
    assert mail.sent == [] and gw.marked == []


def test_one_failing_reminder_is_logged_and_does_not_stop_the_others(caplog):
    good, bad = sub(renewal=date(2027, 7, 1)), {**sub(renewal=date(2027, 7, 1)), "id": "sub_2", "customer": "cus_none"}
    gw, mail = FakeBilling([bad, good]), type("M", (), {"sent": [], "send": lambda self, *a: self.sent.append(a)})()
    with caplog.at_level("ERROR", logger="doodoc.reminders"):
        assert reminders.run_once(gw, mail, today=date(2027, 6, 20)) == {"checked": 2, "sent": 1, "failed": 1}
    assert "sub_2" in caplog.text and "FAILED" in caplog.text


# ---- what the emails must say, and consistency with the website ----

def test_reminder_contains_everything_the_rules_require():
    _, body = notices.reminder("standard", "year", 7000, date(2028, 3, 10), 7000, "https://doodoc.test")
    for needle in ("Renewal payment: £70, on 10 March 2028", "unless you end your membership", "same price as your last payment",
                   "until you end your membership", "at least £70", "next renewal after this one is on 10 March 2029",
                   "Manage or cancel your membership", "Do this before 10 March 2028", "hello@doodoc.co.uk", "14-day right to cancel"):
        assert needle in body, needle
    assert body.startswith("YOUR DOODOC MEMBERSHIP RENEWS ON")          # the key fact comes first


def test_reminder_flags_a_price_change():
    _, body = notices.reminder("standard", "month", 800, date(2027, 7, 1), 700, "https://doodoc.test")
    assert "£1 more" in body


def test_cooling_off_notice_states_dates_how_to_cancel_and_the_refund():
    subject, body = notices.cooling_off("standard", 7000, date(2028, 3, 10), "https://doodoc.test")
    assert "14-day right to cancel" in subject
    for needle in ("start on 10 March 2028", "end on 24 March 2028", "without penalty", "Manage or cancel your membership",
                   "£0.19 a day", "within 14 days"):
        assert needle in body, needle


def test_end_of_contract_notice_states_the_date():
    assert "will end on 1 March 2027" in notices.end_of_contract("pro", date(2027, 3, 1), False, "https://d.test")[0]
    assert "ended on 5 January 2027" in notices.end_of_contract("pro", date(2027, 1, 5), True, "https://d.test")[0]


def test_backend_and_website_agree_on_version_timings_and_company_details():
    plans = (FRONTEND / "plans.ts").read_text(encoding="utf-8")
    assert f"LEGAL_VERSION = '{notices.LEGAL_VERSION}'" in plans
    lo, hi = notices.REMINDER_LATE
    assert f"between {lo} and {hi} days before" in plans and "30 to 45 days before" in plans
    company = (FRONTEND / "company.ts").read_text(encoding="utf-8")
    assert notices.SUPPORT in company and notices.OPERATOR in company
