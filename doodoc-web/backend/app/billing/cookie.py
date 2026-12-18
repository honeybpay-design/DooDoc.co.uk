"""Signed membership cookie: customer id + expiry, HMAC-SHA256. Holds no tier; the tier is always
re-checked against Stripe so a cancelled or expired subscription stops working."""
import base64
import hashlib
import hmac
import time

COOKIE = "doodoc_member"
MAX_AGE = 90 * 24 * 3600
# The cookie is re-issued (sliding expiry) when a member is active and it has used up more than this much of its life.
REFRESH_AFTER = 24 * 3600


def _sig(secret: str, msg: str) -> str:
    return base64.urlsafe_b64encode(hmac.new(secret.encode(), msg.encode(), hashlib.sha256).digest()).decode().rstrip("=")


def make(secret: str, customer_id: str, now: float | None = None) -> str:
    exp = int((now if now is not None else time.time()) + MAX_AGE)
    msg = f"{customer_id}|{exp}"
    return f"{msg}|{_sig(secret, msg)}"


def read_with_expiry(secret: str, value: str | None, now: float | None = None) -> tuple[str, int] | None:
    """Return (customer id, expiry timestamp) if the cookie is genuine and unexpired, else None."""
    try:
        customer, exp, sig = (value or "").split("|")
        if not hmac.compare_digest(sig, _sig(secret, f"{customer}|{exp}")):
            return None
        if int(exp) < (now if now is not None else time.time()):
            return None
        return (customer, int(exp)) if customer.startswith("cus_") else None
    except ValueError:
        return None


def read(secret: str, value: str | None, now: float | None = None) -> str | None:
    """Return the customer id if the cookie is genuine and unexpired, else None."""
    found = read_with_expiry(secret, value, now)
    return found[0] if found else None


def needs_refresh(expiry: int, now: float | None = None) -> bool:
    """True when the cookie has less than (MAX_AGE - REFRESH_AFTER) left, i.e. it is older than a day."""
    return expiry - (now if now is not None else time.time()) < MAX_AGE - REFRESH_AFTER


def set_member(resp, secret: str, customer_id: str) -> None:
    """Attach the membership cookie to a response (one place, so every issue path has identical flags)."""
    resp.set_cookie(COOKIE, make(secret, customer_id), max_age=MAX_AGE, httponly=True, secure=True,
                    samesite="lax", path="/")


def clear(resp) -> None:
    """Sign out: expire the membership cookie with the same flags it was set with."""
    resp.delete_cookie(COOKIE, httponly=True, secure=True, samesite="lax", path="/")


RESTORE_TTL = 20 * 60


def make_restore(secret: str, customer_id: str, now: float | None = None) -> str:
    """Token for the emailed sign-in link. Different shape and purpose tag from the member cookie."""
    msg = f"r|{customer_id}|{int((now if now is not None else time.time()) + RESTORE_TTL)}"
    return f"{msg}|{_sig(secret, msg)}"


def read_restore(secret: str, value: str | None, now: float | None = None) -> str | None:
    try:
        tag, customer, exp, sig = (value or "").split("|")
        if tag != "r" or not hmac.compare_digest(sig, _sig(secret, f"r|{customer}|{exp}")):
            return None
        if int(exp) < (now if now is not None else time.time()):
            return None
        return customer if customer.startswith("cus_") else None
    except ValueError:
        return None
