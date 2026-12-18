"""Membership tier for the current request.

Free unless a genuine, unexpired membership cookie points at a Stripe customer that has an active
subscription. Any failure (billing not configured, bad cookie, Stripe error) resolves to 'free', so paid
content stays locked (fail closed) - with one deliberate exception below.

Stripe is only ever called on a cache miss, and never while it is misbehaving:
- The tier is cached for TTL seconds.
- If Stripe fails, a circuit breaker stops all calls for BACKOFF seconds, so a Stripe slowdown cannot tie up
  the server's worker threads (and with them the health check).
- While Stripe is unavailable, a member whose tier was confirmed within the last STALE_MAX seconds keeps it
  (stale-if-error), so a Stripe outage does not lock out people who have paid. Anyone we have never confirmed
  stays free. A webhook that reports a change drops the cached value (forget), so cancellations still bite.
"""
import logging
import time

from fastapi import Request, Response

from .billing import cookie
from .billing.settings import load_settings

log = logging.getLogger("doodoc.membership")

TTL = 300
BACKOFF = 30
STALE_MAX = 6 * 3600
_cache: dict[str, tuple[float, str, float]] = {}  # customer -> (fresh until, tier, confirmed at); monotonic clock
_down_until = 0.0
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
    global _gateway, _down_until
    _gateway = None
    _down_until = 0.0
    _cache.clear()


def forget(customer_id: str | None) -> None:
    """Drop cached state, e.g. after a Stripe webhook says the subscription changed."""
    if customer_id:
        _cache.pop(customer_id, None)
    else:
        _cache.clear()


def _lookup(customer: str) -> str:
    """Tier for a customer, using the cache, the circuit breaker and stale-if-error."""
    global _down_until
    now = time.monotonic()
    hit = _cache.get(customer)
    if hit and hit[0] > now:
        return hit[1]
    stale = hit[1] if hit and now - hit[2] < STALE_MAX else "free"
    if now < _down_until:
        return stale
    try:
        tier = get_gateway().tier_for(customer)
    except Exception as e:
        _down_until = now + BACKOFF
        log.warning("Stripe tier lookup failed (%s); pausing Stripe calls for %ss, serving %s",
                    type(e).__name__, BACKOFF, "last known tier" if stale != "free" else "free")
        return stale
    _cache[customer] = (now + TTL, tier, now)
    return tier


def get_tier(request: Request, response: Response) -> str:
    s = load_settings()
    if s is None:
        return "free"
    found = cookie.read_with_expiry(s.session_secret, request.cookies.get(cookie.COOKIE))
    if found is None:
        return "free"
    customer, expiry = found
    tier = _lookup(customer)
    if tier != "free" and cookie.needs_refresh(expiry):
        cookie.set_member(response, s.session_secret, customer)  # sliding expiry: active members stay signed in
    return tier
