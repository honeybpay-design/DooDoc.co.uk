"""Origin lock: only requests that came through our Front Door (and so the WAF and its rate limit) are served.

The X-Azure-FDID header alone is not enough: the Front Door id is not a secret, so anyone who finds the container's own
address could send it and skip the WAF. Front Door is therefore set (a rules-engine action) to add a second header,
X-Origin-Verify, carrying a secret that only Front Door and this app know.

ORIGIN_SECRET unset            lock off (local development, dev environment)
ORIGIN_SECRET set, ORIGIN_LOCK=report    never blocks, but answers X-Origin-Check: ok|missing|bad, so a rollout can confirm that
                                         Front Door is adding the header before anything is enforced
ORIGIN_SECRET set, ORIGIN_LOCK=enforce   403 unless the header matches (constant-time compare). /v1/health stays open for probes.
"""
import hmac
import logging
import os
import time

HEADER = "x-origin-verify"
log = logging.getLogger("doodoc.origin")
_last_warning = 0.0


def check(headers) -> str | None:
    """None when the lock is off; otherwise 'ok', 'missing' or 'bad'."""
    secret = os.environ.get("ORIGIN_SECRET", "")
    if not secret:
        return None
    sent = headers.get(HEADER, "")
    if not sent:
        return "missing"
    return "ok" if hmac.compare_digest(sent.encode(), secret.encode()) else "bad"


def enforcing() -> bool:
    return os.environ.get("ORIGIN_LOCK", "enforce") == "enforce"


def warn_rejected(result: str) -> None:
    """One warning a minute at most, so an attack cannot flood the logs (the count is in the request metrics anyway)."""
    global _last_warning
    now = time.monotonic()
    if now - _last_warning > 60:
        _last_warning = now
        log.warning("request rejected: origin verification header %s (direct access, or Front Door is not adding it)", result)
