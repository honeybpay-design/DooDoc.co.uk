import hashlib
import logging
import re
import time
from collections import OrderedDict
from datetime import UTC, date, datetime
from typing import Literal
from urllib.parse import quote

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field

from .. import membership
from ..ratelimit import RateLimiter, client_ip
from . import cookie, notices
from .mailer import load_mailer
from .settings import load_settings

log = logging.getLogger("doodoc.billing")
router = APIRouter(prefix="/v1")
limiter = RateLimiter(limit=10, window_seconds=60)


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
def status(request: Request, tier: str = Depends(membership.get_tier)):
    # Membership opens only when email works too: confirmations, reminders and end-of-contract notices are legal duties.
    enabled = load_settings() is not None and load_mailer() is not None
    return {"enabled": enabled, "tier": tier, "restore": enabled}


@router.post("/billing/checkout")
def checkout(body: CheckoutIn, request: Request, tier: str = Depends(membership.get_tier)):
    limiter.check(client_ip(request))
    gw = _gw()
    if load_mailer() is None:
        raise HTTPException(503, "Membership is not open yet.")
    if not body.consent_immediate_access:
        raise HTTPException(400, "Please confirm that you want your membership to start straight away.")
    if tier != "free":
        # A member on this device must use the portal to change plan, otherwise they would be billed twice.
        raise HTTPException(409, "You already have an active membership. Use Manage membership to change or cancel it.")
    price = gw.s.prices.get(f"{body.plan}:{body.interval}")
    if not price:
        raise HTTPException(400, "Unknown plan")
    base = gw.s.base_url
    record = {"plan": body.plan, "interval": body.interval, "immediate_access_consent_at": _now_iso(),
              "legal_version": notices.LEGAL_VERSION, "legal_version_shown": body.legal_version}
    url = gw.create_checkout(price, f"{base}/v1/billing/success?session_id={{CHECKOUT_SESSION_ID}}", f"{base}/#/pricing",
                             interval=body.interval, metadata=record)
    return {"url": url}


@router.get("/billing/success")
def success(session_id: str, request: Request):
    """Stripe returns here after Checkout. Only a completed, paid subscription session gets a cookie."""
    gw = _gw()
    try:
        sess = gw.get_checkout(session_id)
    except Exception:
        raise HTTPException(400, "Could not verify the payment.")
    ok = (sess["mode"] == "subscription" and sess["status"] == "complete"
          and sess["payment_status"] in ("paid", "no_payment_required") and sess["customer"])
    if not ok:
        raise HTTPException(400, "Payment not completed.")
    membership.forget(sess["customer"])
    _confirm_consent(gw, session_id, sess)
    resp = RedirectResponse(f"{gw.s.base_url}/#/learn", status_code=303)
    cookie.set_member(resp, gw.s.session_secret, sess["customer"])
    return resp


@router.post("/billing/portal")
def portal(request: Request):
    limiter.check(client_ip(request))
    gw = _gw()
    customer = cookie.read(gw.s.session_secret, request.cookies.get(cookie.COOKIE))
    if customer is None:
        raise HTTPException(401, "No membership on this device.")
    return {"url": gw.portal_url(customer, f"{gw.s.base_url}/#/learn")}


def _dig(obj, *path):
    """obj[a][b]... for plain dicts and Stripe SDK objects alike; None if any step is missing."""
    for key in path:
        try:
            obj = obj[key]
        except (KeyError, IndexError, TypeError):
            return None
    return obj


def _customer_of(obj):
    """Stripe SDK event objects are not dicts (they have no .get), so index with [] and tolerate a missing key."""
    return _dig(obj, "customer")


_events_done: "OrderedDict[str, None]" = OrderedDict()   # webhook events already handled (Stripe can deliver twice)


def _send_notice(gw, to: str | None, subject_body: tuple[str, str], what: str) -> None:
    mailer = load_mailer()
    if mailer is None or not to:
        log.error("%s notice could not be sent: no mailer or no address", what)
        return
    try:
        mailer.send(to, *subject_body)
    except Exception as e:
        log.error("%s notice email failed: %s", what, type(e).__name__)


def _notify(event) -> None:
    """Send the legally required notices that a Stripe event triggers. Runs after the webhook has answered."""
    try:
        gw = membership.get_gateway()
        if gw is None:
            return
        typ, obj = str(event["type"]), event["data"]["object"]
        event_id = _dig(event, "id")
        if event_id and not _remember(_events_done, str(event_id)):
            return
        base = gw.s.base_url
        # Subscriptions list their price under items; invoice lines moved it to pricing.price_details in newer API versions.
        price_id = (_dig(obj, "items", "data", 0, "price", "id") or _dig(obj, "lines", "data", 0, "price", "id")
                    or _dig(obj, "lines", "data", 0, "pricing", "price_details", "price"))
        key = next((k for k, pid in gw.s.prices.items() if pid == price_id), None)
        plan = key.split(":")[0] if key else None
        interval = key.split(":")[1] if key else None
        if typ == "customer.subscription.updated":
            was = _dig(event, "data", "previous_attributes", "cancel_at_period_end")
            if _dig(obj, "cancel_at_period_end") is True and was is False and plan:
                ends = date.fromtimestamp(_dig(obj, "current_period_end") or _dig(obj, "items", "data", 0, "current_period_end"))
                _send_notice(gw, gw.customer_email(_customer_of(obj)), notices.end_of_contract(plan, ends, False, base), "end-of-contract")
        elif typ == "customer.subscription.deleted":
            # A deletion at the end of a period we already told them about needs no second notice.
            if _dig(obj, "cancel_at_period_end") is not True and _dig(obj, "cancellation_details", "reason") == "cancellation_requested" and plan:
                _send_notice(gw, gw.customer_email(_customer_of(obj)), notices.end_of_contract(plan, date.today(), True, base), "end-of-contract")
        elif typ == "invoice.paid":
            if _dig(obj, "billing_reason") == "subscription_cycle" and interval == "year" and plan:
                _send_notice(gw, _dig(obj, "customer_email") or gw.customer_email(_customer_of(obj)),
                             notices.cooling_off(plan, int(_dig(obj, "amount_paid") or 0), date.today(), base), "cooling-off")
    except Exception as e:  # a failed notice must never turn into a webhook error (Stripe would keep retrying)
        log.error("notice for Stripe event failed: %s", type(e).__name__)


@router.post("/webhooks/stripe")
async def stripe_webhook(request: Request, background: BackgroundTasks):
    gw = _gw()
    try:
        event = gw.verify_event(await request.body(), request.headers.get("stripe-signature", ""))
    except Exception:
        log.warning("Stripe webhook rejected: signature check failed (is STRIPE_WEBHOOK_SECRET correct for this endpoint?)")
        raise HTTPException(400, "Invalid signature")
    obj = event["data"]["object"]
    if str(event["type"]).startswith(("customer.subscription.", "invoice.")):
        membership.forget(_customer_of(obj))
    background.add_task(_notify, event)
    return Response(status_code=200)


EMAIL_RE = re.compile(r"^[^\s@<>]+@[^\s@<>]+\.[^\s@<>]+$")
RESTORE_GAP = 15 * 60
_restore_sent: dict[str, float] = {}


class RestoreIn(BaseModel):
    email: str = Field(max_length=254)


def _send_restore(email: str) -> None:
    """Runs after the response is sent, so the reply never reveals whether the address has a membership."""
    try:
        gw, mailer = membership.get_gateway(), load_mailer()
        if gw is None or mailer is None:
            return
        customer = gw.active_customer_for_email(email)
        if customer is None:
            return
        token = cookie.make_restore(gw.s.session_secret, customer)
        link = f"{gw.s.base_url}/v1/billing/restore/confirm?token={quote(token, safe='')}"
        mailer.send(email, "Your DooDoc sign-in link",
                    "Hello,\n\nUse this link to get back into your DooDoc membership on this device. It works for 20 minutes:\n\n"
                    f"{link}\n\nIf you did not ask for this, you can ignore this email. Nobody can use the link without it.\n\nDooDoc")
    except Exception as e:  # never surface or log the address; a failed send simply means no email
        log.warning("membership restore email failed: %s", type(e).__name__)
        return


@router.post("/billing/restore", status_code=202)
def restore(body: RestoreIn, request: Request, background: BackgroundTasks):
    """Email a one-time-style sign-in link to a member who lost their cookie (new device, cleared cookies)."""
    limiter.check(client_ip(request))
    _gw()
    if load_mailer() is None:
        raise HTTPException(503, "Membership restore is not available yet.")
    email = body.email.strip()
    if not EMAIL_RE.match(email):
        raise HTTPException(422, "Enter a valid email address.")
    key, now = hashlib.sha256(email.lower().encode()).hexdigest(), time.monotonic()
    if now - _restore_sent.get(key, -RESTORE_GAP) >= RESTORE_GAP:  # at most one email per address per 15 minutes
        _restore_sent[key] = now
        if len(_restore_sent) > 10_000:
            _restore_sent.clear()
        background.add_task(_send_restore, email)
    return {"ok": True, "message": "If that email has an active membership, we have sent a sign-in link. It works for 20 minutes."}


@router.post("/billing/signout", status_code=204)
def signout():
    """Forget this browser. Needs no billing setup and reveals nothing; the subscription itself is untouched."""
    resp = Response(status_code=204)
    cookie.clear(resp)
    return resp


@router.get("/billing/restore/confirm")
def restore_confirm(token: str, request: Request):
    gw = _gw()
    customer = cookie.read_restore(gw.s.session_secret, token)
    if customer is None:
        raise HTTPException(400, "This link has expired or is not valid. Please ask for a new one.")
    membership.forget(customer)
    try:
        active = gw.tier_for(customer) != "free"
    except Exception:
        active = False
    if not active:
        raise HTTPException(400, "No active membership found for this link.")
    resp = RedirectResponse(f"{gw.s.base_url}/#/learn", status_code=303)
    cookie.set_member(resp, gw.s.session_secret, customer)
    return resp
