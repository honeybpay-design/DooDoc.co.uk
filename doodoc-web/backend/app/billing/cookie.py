"""Signed membership cookie: customer id + expiry, HMAC-SHA256. Holds no tier; the tier is always
re-checked against Stripe so a cancelled or expired subscription stops working."""
import base64
import hashlib
import hmac
import time

COOKIE = "doodoc_member"
MAX_AGE = 7 * 24 * 3600


def _sig(secret: str, msg: str) -> str:
    return base64.urlsafe_b64encode(hmac.new(secret.encode(), msg.encode(), hashlib.sha256).digest()).decode().rstrip("=")


def make(secret: str, customer_id: str, now: float | None = None) -> str:
    exp = int((now if now is not None else time.time()) + MAX_AGE)
    msg = f"{customer_id}|{exp}"
    return f"{msg}|{_sig(secret, msg)}"


def read(secret: str, value: str | None, now: float | None = None) -> str | None:
    """Return the customer id if the cookie is genuine and unexpired, else None."""
    try:
        customer, exp, sig = (value or "").split("|")
        if not hmac.compare_digest(sig, _sig(secret, f"{customer}|{exp}")):
            return None
        if int(exp) < (now if now is not None else time.time()):
            return None
        return customer if customer.startswith("cus_") else None
    except ValueError:
        return None
