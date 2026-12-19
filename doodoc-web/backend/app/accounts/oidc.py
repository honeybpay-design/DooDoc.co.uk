"""OpenID Connect authorization-code flow with PKCE against Microsoft Entra External ID (customer tenant).

Configuration (all from the environment; the client secret arrives from Key Vault through Container Apps):
  OIDC_AUTHORITY       e.g. https://<name>.ciamlogin.com/<tenant-id>/v2.0   (discovery lives under .well-known)
  OIDC_CLIENT_ID       the app registration's application (client) id
  OIDC_CLIENT_SECRET   the app registration's client secret
  PUBLIC_ORIGIN        https://doodoc.co.uk  (the redirect URI is PUBLIC_ORIGIN + /v1/auth/callback)
Anything missing means sign-in is off: load_settings() returns None and the API answers 503 instead of failing at start-up.
"""
import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from dataclasses import dataclass
from urllib.parse import urlencode

import jwt
import requests

from ..config import is_local_environment, public_origin

CALLBACK_PATH = "/v1/auth/callback"
PENDING_TTL = 10 * 60
HTTP_TIMEOUT = 5


@dataclass(frozen=True)
class OidcSettings:
    authority: str
    client_id: str
    client_secret: str
    origin: str
    session_secret: str

    @property
    def redirect_uri(self) -> str:
        return self.origin + CALLBACK_PATH


def load_settings() -> OidcSettings | None:
    s = OidcSettings(
        authority=os.environ.get("OIDC_AUTHORITY", "").rstrip("/"),
        client_id=os.environ.get("OIDC_CLIENT_ID", ""),
        client_secret=os.environ.get("OIDC_CLIENT_SECRET", ""),
        origin=public_origin(),
        session_secret=os.environ.get("SESSION_SECRET", ""),
    )
    if not (s.authority and s.client_id and s.client_secret and s.origin) or len(s.session_secret) < 32:
        return None
    if not (_secure(s.authority) and _secure(s.origin)):
        return None
    return s


def _secure(url: str) -> bool:
    """https only; plain http to localhost is allowed for local development (ENVIRONMENT=local) and nothing else."""
    return url.startswith("https://") or (is_local_environment() and url.startswith(("http://localhost", "http://127.0.0.1")))


class AuthError(Exception):
    """Sign-in failed for a reason we can name in the log (never the token, code or secret itself)."""


# --- the pending sign-in (state, nonce, PKCE verifier) lives in a short-lived signed cookie, so no server memory is needed ---

def _sig(secret: str, msg: str) -> str:
    return base64.urlsafe_b64encode(hmac.new(secret.encode(), msg.encode(), hashlib.sha256).digest()).decode().rstrip("=")


def pack_pending(secret: str, data: dict, now: float | None = None) -> str:
    body = base64.urlsafe_b64encode(json.dumps({**data, "exp": int((now or time.time()) + PENDING_TTL)}).encode()).decode()
    return f"{body}.{_sig(secret, body)}"


def unpack_pending(secret: str, value: str | None, now: float | None = None) -> dict | None:
    try:
        body, sig = (value or "").rsplit(".", 1)
        if not hmac.compare_digest(sig, _sig(secret, body)):
            return None
        data = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
        return data if data["exp"] >= (now or time.time()) else None
    except (ValueError, KeyError, TypeError):
        return None


def new_request() -> dict:
    verifier = secrets.token_urlsafe(64)
    return {"state": secrets.token_urlsafe(24), "nonce": secrets.token_urlsafe(24), "verifier": verifier}


def challenge(verifier: str) -> str:
    return base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")


# --- talking to the identity provider ---

_discovery: dict[str, tuple[float, dict]] = {}
_jwks: dict[str, jwt.PyJWKClient] = {}


def discovery(s: OidcSettings) -> dict:
    hit = _discovery.get(s.authority)
    if hit and hit[0] > time.monotonic():
        return hit[1]
    r = requests.get(f"{s.authority}/.well-known/openid-configuration", timeout=HTTP_TIMEOUT)
    r.raise_for_status()
    doc = r.json()
    for k in ("authorization_endpoint", "token_endpoint", "jwks_uri", "issuer"):
        v = doc.get(k)
        if not isinstance(v, str) or (k != "issuer" and not _secure(v)):
            raise AuthError("discovery document is incomplete or insecure")
    _discovery[s.authority] = (time.monotonic() + 3600, doc)
    return doc


def authorize_url(s: OidcSettings, req: dict, signup: bool = False, login_hint: str | None = None, reauth: bool = False) -> str:
    params = {"client_id": s.client_id, "response_type": "code", "redirect_uri": s.redirect_uri,
              "response_mode": "query", "scope": "openid profile email", "state": req["state"], "nonce": req["nonce"],
              "code_challenge": challenge(req["verifier"]), "code_challenge_method": "S256"}
    if signup:
        params["prompt"] = "create"   # Entra External ID: open on the sign-up page of the SignUp_SignIn user flow
    if reauth:
        params["prompt"] = "login"   # ask for the credentials again even if the provider still has a session for this browser
    if login_hint:
        params["login_hint"] = login_hint
    return f"{discovery(s)['authorization_endpoint']}?{urlencode(params)}"


def exchange_code(s: OidcSettings, code: str, verifier: str) -> dict:
    r = requests.post(discovery(s)["token_endpoint"], timeout=HTTP_TIMEOUT, data={
        "grant_type": "authorization_code", "code": code, "redirect_uri": s.redirect_uri, "client_id": s.client_id,
        "client_secret": s.client_secret, "code_verifier": verifier})
    if r.status_code != 200:
        raise AuthError(f"token endpoint answered {r.status_code}")
    return r.json()


def verify_id_token(s: OidcSettings, id_token: str, nonce: str) -> dict:
    """Check signature (JWKS), issuer, audience, expiry and nonce. Returns the claims."""
    doc = discovery(s)
    client = _jwks.get(doc["jwks_uri"]) or _jwks.setdefault(doc["jwks_uri"], jwt.PyJWKClient(doc["jwks_uri"], timeout=HTTP_TIMEOUT))
    try:
        key = client.get_signing_key_from_jwt(id_token).key
        claims = jwt.decode(id_token, key, algorithms=["RS256"], audience=s.client_id, issuer=doc["issuer"],
                            options={"require": ["exp", "iat", "iss", "aud", "sub"]}, leeway=60)
    except jwt.PyJWTError as e:
        raise AuthError(f"id token rejected: {type(e).__name__}") from e
    if not hmac.compare_digest(str(claims.get("nonce", "")), nonce):
        raise AuthError("id token nonce mismatch")
    return claims


def email_of(claims: dict) -> str | None:
    emails = claims.get("emails")
    for v in (claims.get("email"), emails[0] if isinstance(emails, list) and emails else None, claims.get("preferred_username")):
        if isinstance(v, str) and "@" in v:
            return v[:320]
    return None
