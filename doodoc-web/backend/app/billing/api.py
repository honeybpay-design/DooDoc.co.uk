import logging
import time
from collections import OrderedDict
from datetime import UTC, date, datetime
from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import entitlements, membership
from ..accounts import oidc, sessions
from ..auth import Principal, current_principal
from ..db import get_session
from ..entitlements import Identity, identify
from ..models import BillingCustomer, Invoice, Subscription
from ..ratelimit import RateLimiter, client_ip
from . import notices
from .mailer import load_mailer
from .settings import load_settings
from .state import dig
from .webhook import apply_checkout, apply_event

log = logging.getLogger("doodoc.billing")
router = APIRouter(prefix="/v1")
limiter = RateLimiter(limit=10, window_seconds=60, name="billing")


def _gw():
    gw = membership.get_gateway()
    if gw is None:
        raise HTTPException(503, "Membership is not open yet.")
    return gw


class CheckoutIn(BaseModel):
    plan: Literal["standard", "pro"]
    interval: Literal["month", "year"]
    # The customer's separate, express request to start straight away (they lose the 14-day right to cancel).
    # Not the same as accepting the Terms, so the server insists on it and records when it was given.
    consent_immediate_access: bool = False
    legal_version: str = Field(default="", max_length=60)


def _now_iso() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")


_confirmed: "OrderedDict[str, None]" = OrderedDict()   # Checkout sessions we have already emailed about (this replica)


def _remember(seen: "OrderedDict[str, None]", key: str, limit: int = 2000) -> bool:
    """True the first time a key is seen. Bounded, oldest forgotten first."""
    if key in seen:
        return False
    seen[key] = None
    while len(seen) > limit:
        seen.popitem(last=False)
    return True


def _confirm_consent(gw, session_id: str, sess: dict) -> None:
    """Email the customer confirmation of their consent, as the law requires before their access begins.

    Best effort: if email fails we still let a paying customer in (and log loudly), because the alternative is
    locking out someone who paid. Without the confirmation they would keep their 14-day right to cancel.
    """
    mailer, to, md = load_mailer(), sess.get("email"), sess.get("metadata") or {}
    if mailer is None or not to or md.get("plan") not in notices.PLAN_NAME or md.get("interval") not in notices.PERIOD:
        log.error("consent confirmation could not be sent: no mailer, address or plan details for a paid session")
        return
    if not _remember(_confirmed, session_id):
        return
    try:
        amount = gw.amount_pence(gw.s.prices[f"{md['plan']}:{md['interval']}"])
        subject, text = notices.confirmation(md["plan"], md["interval"], amount,
                                             md.get("immediate_access_consent_at", ""), gw.s.base_url)
        mailer.send(to, subject, text)
    except Exception as e:
        _confirmed.pop(session_id, None)
        log.error("consent confirmation email failed: %s", type(e).__name__)


@router.get("/billing/status")
def status(who: Identity = Depends(identify)):
    # Membership opens only when sign-in and email both work: accounts own subscriptions, and confirmations, reminders
    # and end-of-contract notices are legal duties.
    enabled = load_settings() is not None and load_mailer() is not None and oidc.load_settings() is not None
    return {"enabled": enabled, "tier": who.tier, "signed_in": who.signed_in}


@router.post("/billing/checkout")
def checkout(body: CheckoutIn, request: Request, p: Principal = Depends(current_principal),
             db: Session = Depends(get_session)):
    limiter.check(client_ip(request))
    gw = _gw()
    if load_mailer() is None:
        raise HTTPException(503, "Membership is not open yet.")
    if not body.consent_immediate_access:
        raise HTTPException(400, "Please confirm that you want your membership to start straight away.")
    if entitlements.tier_for_tenant(db, p.tenant_id) != "free":
        # A member must use the portal to change plan, otherwise they would be billed twice.
        raise HTTPException(409, "You already have an active membership. Use Manage membership to change or cancel it.")
    price = gw.s.prices.get(f"{body.plan}:{body.interval}")   # the server's own allow-list of prices; the client never sends a price id
    if not price:
        raise HTTPException(400, "Unknown plan")
    base = gw.s.base_url
    record = {"plan": body.plan, "interval": body.interval, "immediate_access_consent_at": _now_iso(),
              "legal_version": notices.LEGAL_VERSION, "legal_version_shown": body.legal_version,
              "tenant_id": p.tenant_id, "user_id": p.user_id or ""}
    known = db.scalar(select(BillingCustomer.stripe_customer_id).where(BillingCustomer.tenant_id == p.tenant_id))
    url = gw.create_checkout(price, f"{base}/v1/billing/success?session_id={{CHECKOUT_SESSION_ID}}", f"{base}/#/pricing",
                             interval=body.interval, metadata=record, client_reference_id=p.tenant_id,
                             customer=known, customer_email=None if known else p.email)
    log.info("checkout started plan=%s interval=%s tenant=%s", body.plan, body.interval, p.tenant_id)
    return {"url": url}


@router.get("/billing/success")
def success(session_id: str, request: Request, db: Session = Depends(get_session)):
    """Stripe returns here after Checkout. We read the session back from Stripe (never trusting the URL), and if it is a
    paid subscription for the signed-in workspace we store the subscription now, so access starts before the webhook arrives."""
    gw = _gw()
    base = gw.s.base_url
    try:
        sess = gw.get_checkout(session_id)
    except Exception:
        raise HTTPException(400, "Could not verify the payment.")
    ok = (sess["mode"] == "subscription" and sess["status"] == "complete"
          and sess["payment_status"] in ("paid", "no_payment_required") and sess["customer"] and sess.get("subscription"))
    if not ok:
        raise HTTPException(400, "Payment not completed.")
    found = sessions.lookup(db, request.cookies.get(sessions.COOKIE))
    if found is None or found.tenant_id != sess.get("client_reference_id"):
        # Not signed in (or a different account): the webhook still applies the purchase; ask them to sign in to see it.
        return RedirectResponse(f"{base}/#/signin?next=account", status_code=303)
    apply_checkout(db, gw, found.tenant_id, sess["customer"], sess["subscription"])
    db.commit()
    _confirm_consent(gw, session_id, sess)
    return RedirectResponse(f"{base}/#/account?checkout=success", status_code=303)


@router.post("/billing/portal")
def portal(request: Request, p: Principal = Depends(current_principal), db: Session = Depends(get_session)):
    limiter.check(client_ip(request))
    gw = _gw()
    customer = db.scalar(select(BillingCustomer.stripe_customer_id).where(BillingCustomer.tenant_id == p.tenant_id))
    if customer is None:
        raise HTTPException(404, "There is no membership to manage yet.")
    return {"url": gw.portal_url(customer, f"{gw.s.base_url}/#/account")}


@router.get("/account")
def account(p: Principal = Depends(current_principal), db: Session = Depends(get_session)):
    sub = db.get(Subscription, p.tenant_id)
    tier = entitlements.tier_of(sub)
    used = db.scalar(select(func.count()).select_from(Invoice).where(Invoice.tenant_id == p.tenant_id)) or 0
    out = {"email": p.email, "tier": tier, "subscription": None,
           "invoices": {"saved": used, "limit": entitlements.invoice_limit(tier)}}
    if sub is not None:
        end = sessions.aware(sub.current_period_end).date().isoformat() if sub.current_period_end else None
        out["subscription"] = {"plan": sub.plan, "interval": sub.interval, "status": sub.status,
                               "current_period_end": end, "cancel_at_period_end": sub.cancel_at_period_end,
                               "access_until": end if tier != "free" and (sub.cancel_at_period_end or sub.status == "past_due") else None}
    return out


def _notify(event) -> None:
    """Send the legally required notices that a Stripe event triggers. Runs after the webhook has answered, and only for an
    event we had not seen before (the database dedupe happens first)."""
    try:
        gw = membership.get_gateway()
        if gw is None:
            return
        typ, obj = str(event["type"]), event["data"]["object"]
        base = gw.s.base_url
        # Subscriptions list their price under items; invoice lines moved it to pricing.price_details in newer API versions.
        price_id = (dig(obj, "items", "data", 0, "price", "id") or dig(obj, "lines", "data", 0, "price", "id")
                    or dig(obj, "lines", "data", 0, "pricing", "price_details", "price"))
        key = next((k for k, pid in gw.s.prices.items() if pid == price_id), None)
        plan = key.split(":")[0] if key else None
        interval = key.split(":")[1] if key else None
        customer = dig(obj, "customer")
        if typ == "customer.subscription.updated":
            was = dig(event, "data", "previous_attributes", "cancel_at_period_end")
            if dig(obj, "cancel_at_period_end") is True and was is False and plan:
                ends = date.fromtimestamp(dig(obj, "current_period_end") or dig(obj, "items", "data", 0, "current_period_end"))
                _send_notice(gw.customer_email(customer), notices.end_of_contract(plan, ends, False, base), "end-of-contract")
        elif typ == "customer.subscription.deleted":
            # A deletion at the end of a period we already told them about needs no second notice.
            if dig(obj, "cancel_at_period_end") is not True and dig(obj, "cancellation_details", "reason") == "cancellation_requested" and plan:
                _send_notice(gw.customer_email(customer), notices.end_of_contract(plan, date.today(), True, base), "end-of-contract")
        elif typ == "invoice.paid":
            if dig(obj, "billing_reason") == "subscription_cycle" and interval == "year" and plan:
                _send_notice(dig(obj, "customer_email") or gw.customer_email(customer),
                             notices.cooling_off(plan, int(dig(obj, "amount_paid") or 0), date.today(), base), "cooling-off")
    except Exception as e:  # a failed notice must never turn into a webhook error (Stripe would keep retrying)
        log.error("notice for Stripe event failed: %s", type(e).__name__)


def _send_notice(to: str | None, subject_body: tuple[str, str], what: str) -> None:
    mailer = load_mailer()
    if mailer is None or not to:
        log.error("%s notice could not be sent: no mailer or no address", what)
        return
    try:
        mailer.send(to, *subject_body)
    except Exception as e:
        log.error("%s notice email failed: %s", what, type(e).__name__)


@router.post("/webhooks/stripe")
async def stripe_webhook(request: Request, background: BackgroundTasks, db: Session = Depends(get_session)):
    gw = _gw()
    try:
        event = gw.verify_event(await request.body(), request.headers.get("stripe-signature", ""))
    except Exception:
        log.warning("Stripe webhook rejected: signature check failed (is STRIPE_WEBHOOK_SECRET correct for this endpoint?)")
        raise HTTPException(400, "Invalid signature")
    outcome = apply_event(db, gw, event)   # raises on a database error: Stripe then redelivers, and nothing was half-applied
    db.commit()
    if outcome != "duplicate":
        background.add_task(_notify, event)
    return Response(status_code=200)
