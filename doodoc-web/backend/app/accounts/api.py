import logging
import re

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from .. import security_log
from ..db import get_session, open_session
from ..entitlements import Identity, identify
from ..ratelimit import RateLimiter, client_ip
from . import oidc, provision, sessions

log = logging.getLogger("doodoc.auth")
router = APIRouter(prefix="/v1/auth")
limiter = RateLimiter(limit=20, window_seconds=60, name="auth")

PENDING_COOKIE = "doodoc_oidc"
NEXT_OK = re.compile(r"^/(workspace|calculator|invoices|learn|tools|pricing|account|money|tax-back|tax-to-grow|updates)$")


def _settings() -> oidc.OidcSettings:
    s = oidc.load_settings()
    if s is None:
        raise HTTPException(503, "Sign-in is not open yet.")
    return s


def _back(origin: str, route: str, **query) -> RedirectResponse:
    q = "".join(f"&{k}={v}" for k, v in query.items())
    resp = RedirectResponse(f"{origin}/#{route}{'?' + q[1:] if q else ''}", status_code=303)
    resp.delete_cookie(PENDING_COOKIE, path="/v1/auth", secure=True, httponly=True, samesite="lax")
    return resp


@router.get("/status")
def status(who: Identity = Depends(identify)):
    """Never 401: the pages call this to decide what to show. Says nothing about anyone but the caller."""
    return {"enabled": oidc.load_settings() is not None, "signed_in": who.signed_in, "email": who.email, "tier": who.tier}


@router.get("/login")
def login(request: Request, mode: str = "signin", next: str = "/account", reauth: int = 0):
    limiter.check(client_ip(request))
    s = _settings()
    req = oidc.new_request()
    req["next"] = next if NEXT_OK.match(next) else "/account"
    try:
        url = oidc.authorize_url(s, req, signup=(mode == "signup" and not reauth), reauth=bool(reauth))
    except Exception as e:
        log.error("auth login failed: identity provider unreachable (%s)", type(e).__name__)
        raise HTTPException(503, "Sign-in is not available right now. Please try again shortly.") from None
    resp = RedirectResponse(url, status_code=302)
    resp.set_cookie(PENDING_COOKIE, oidc.pack_pending(s.session_secret, req), max_age=oidc.PENDING_TTL, httponly=True,
                    secure=True, samesite="lax", path="/v1/auth")
    log.info("auth login started mode=%s", "signup" if mode == "signup" else "signin")
    if reauth:
        security_log.event("reauth_started", logging.INFO)
    return resp


@router.get("/callback")
def callback(request: Request, code: str | None = None, state: str | None = None, error: str | None = None,
             db: Session = Depends(get_session)):
    limiter.check(client_ip(request))
    s = _settings()
    pending = oidc.unpack_pending(s.session_secret, request.cookies.get(PENDING_COOKIE))

    def fail(reason: str) -> RedirectResponse:
        log.warning("auth failure: %s", reason)   # reasons name the check that failed; they never include codes, tokens or addresses
        security_log.event("login_failed", ip=client_ip(request))
        return _back(s.origin, "/signin", error="failed")

    if error:
        return fail(f"identity provider returned error={re.sub(r'[^a-z_]', '', error.lower())[:40]}")
    if pending is None:
        return fail("no pending sign-in (cookie missing, expired or tampered)")
    if not state or state != pending.get("state"):
        return fail("state mismatch")
    if not code:
        return fail("no authorization code")
    try:
        tokens = oidc.exchange_code(s, code, pending["verifier"])
        claims = oidc.verify_id_token(s, tokens.get("id_token", ""), pending["nonce"])
    except oidc.AuthError as e:
        return fail(str(e))
    except Exception as e:
        return fail(f"identity provider call failed ({type(e).__name__})")
    user, tenant_id = provision.user_and_workspace(db, claims["sub"], oidc.email_of(claims))
    sessions.end(db, request.cookies.get(sessions.COOKIE))   # a new sign-in replaces this browser's old session (no session fixation, and the re-check timer restarts)
    token = sessions.create(db, user.id, tenant_id)
    db.commit()
    resp = _back(s.origin, pending.get("next") or "/account")
    sessions.set_cookie(resp, token)
    log.info("auth success user=%s", user.id)
    security_log.event("login_ok", logging.INFO, user=user.id[:8])
    return resp


@router.post("/logout", status_code=204)
def logout(request: Request):
    """End this browser's session. Needs no sign-in and reveals nothing; works even if the database is down."""
    try:
        with open_session() as db:
            sessions.end(db, request.cookies.get(sessions.COOKIE))
            db.commit()
    except Exception as e:
        log.warning("logout could not remove the stored session (%s); the cookie is cleared anyway", type(e).__name__)
    resp = Response(status_code=204)
    sessions.clear_cookie(resp)
    return resp
