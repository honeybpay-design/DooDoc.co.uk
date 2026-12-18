from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
from pydantic import BaseModel

from .. import membership
from ..ratelimit import RateLimiter, client_ip
from . import cookie
from .settings import load_settings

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


@router.get("/billing/status")
def status(request: Request, tier: str = Depends(membership.get_tier)):
    return {"enabled": load_settings() is not None, "tier": tier}


@router.post("/billing/checkout")
def checkout(body: CheckoutIn, request: Request):
    limiter.check(client_ip(request))
    gw = _gw()
    price = gw.s.prices.get(f"{body.plan}:{body.interval}")
    if not price:
        raise HTTPException(400, "Unknown plan")
    base = gw.s.base_url
    url = gw.create_checkout(price, f"{base}/v1/billing/success?session_id={{CHECKOUT_SESSION_ID}}", f"{base}/#/pricing")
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
    resp = RedirectResponse(f"{gw.s.base_url}/#/learn", status_code=303)
    resp.set_cookie(cookie.COOKIE, cookie.make(gw.s.session_secret, sess["customer"]), max_age=cookie.MAX_AGE,
                    httponly=True, secure=True, samesite="lax", path="/")
    return resp


@router.post("/billing/portal")
def portal(request: Request):
    limiter.check(client_ip(request))
    gw = _gw()
    customer = cookie.read(gw.s.session_secret, request.cookies.get(cookie.COOKIE))
    if customer is None:
        raise HTTPException(401, "No membership on this device.")
    return {"url": gw.portal_url(customer, f"{gw.s.base_url}/#/learn")}


@router.post("/webhooks/stripe")
async def stripe_webhook(request: Request):
    gw = _gw()
    try:
        event = gw.verify_event(await request.body(), request.headers.get("stripe-signature", ""))
    except Exception:
        raise HTTPException(400, "Invalid signature")
    obj = event["data"]["object"]
    if str(event["type"]).startswith(("customer.subscription.", "invoice.")):
        membership.forget(obj.get("customer"))
    return Response(status_code=200)
