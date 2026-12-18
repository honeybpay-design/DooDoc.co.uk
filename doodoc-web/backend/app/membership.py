"""Membership tier for the current request.

Free unless a genuine, unexpired membership cookie points at a Stripe customer that has an active
subscription. Any failure (billing not configured, bad cookie, Stripe error) resolves to 'free', so paid
content stays locked (fail closed). The tier is cached briefly to avoid calling Stripe on every request.
"""
import time

from fastapi import Request

from .billing import cookie
from .billing.settings import load_settings

TTL = 300
_cache: dict[str, tuple[float, str]] = {}
_gateway = None


def get_gateway():
    global _gateway
    s = load_settings()
    if s is None:
        return None
    if _gateway is None:
        from .billing.gateway import StripeGateway
        _gateway = StripeGateway(s)
    return _gateway


def reset_for_tests() -> None:
    global _gateway
    _gateway = None
    _cache.clear()


def forget(customer_id: str | None) -> None:
    """Drop cached state, e.g. after a Stripe webhook says the subscription changed."""
    if customer_id:
        _cache.pop(customer_id, None)
    else:
        _cache.clear()


def get_tier(request: Request) -> str:
    s = load_settings()
    if s is None:
        return "free"
    customer = cookie.read(s.session_secret, request.cookies.get(cookie.COOKIE))
    if customer is None:
        return "free"
    hit = _cache.get(customer)
    if hit and hit[0] > time.monotonic():
        return hit[1]
    try:
        tier = get_gateway().tier_for(customer)
    except Exception:
        return "free"
    _cache[customer] = (time.monotonic() + TTL, tier)
    return tier
