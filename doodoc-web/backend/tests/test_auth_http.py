"""The sign-in round trip with nothing in the OIDC module mocked: a small identity provider runs on a local port and answers
discovery, the token endpoint and the JWKS endpoint over real HTTP, exactly where Entra External ID would."""
import base64
import hashlib
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from app.accounts import oidc
from tests.helpers import ENV, new_member, open_session, use_database, web

KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


def b64(n: int) -> str:
    return base64.urlsafe_b64encode(n.to_bytes((n.bit_length() + 7) // 8, "big")).decode().rstrip("=")


class Idp(BaseHTTPRequestHandler):
    codes: dict = {}
    base = ""

    def log_message(self, *a): pass

    def reply(self, obj):
        body = json.dumps(obj).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(body))); self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path.endswith("openid-configuration"):
            b = Idp.base
            self.reply({"issuer": f"{b}/v2.0", "authorization_endpoint": f"{b}/authorize", "token_endpoint": f"{b}/token", "jwks_uri": f"{b}/keys"})
        elif self.path == "/keys":
            n = KEY.public_key().public_numbers()
            self.reply({"keys": [{"kty": "RSA", "kid": "k1", "use": "sig", "alg": "RS256", "n": b64(n.n), "e": b64(n.e)}]})
        else:
            self.send_response(404); self.end_headers()

    def do_POST(self):
        form = parse_qs(self.rfile.read(int(self.headers["Content-Length"])).decode())
        grant = Idp.codes.get(form["code"][0])
        ok = (grant and form["client_secret"] == ["client-secret"] and form["client_id"] == ["client-1"]
              and base64.urlsafe_b64encode(hashlib.sha256(form["code_verifier"][0].encode()).digest()).decode().rstrip("=") == grant["challenge"])
        if not ok:
            self.send_response(400); self.end_headers(); return
        now = int(time.time())
        tok = jwt.encode({"sub": "entra-sub-42", "aud": "client-1", "iss": f"{Idp.base}/v2.0", "iat": now, "exp": now + 600,
                          "nonce": grant["nonce"], "emails": ["real@example.com"]}, KEY, algorithm="RS256", headers={"kid": "k1"})
        self.reply({"id_token": tok, "access_token": "unused", "token_type": "Bearer"})


@pytest.fixture()
def real_idp(monkeypatch, tmp_path):
    srv = HTTPServer(("127.0.0.1", 0), Idp)
    Idp.base = f"http://127.0.0.1:{srv.server_port}"
    Idp.codes = {}
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    use_database(tmp_path, monkeypatch)
    for k, v in ENV.items():
        monkeypatch.setenv(k, v)
    monkeypatch.setenv("OIDC_AUTHORITY", f"{Idp.base}/v2.0")
    oidc._discovery.clear(); oidc._jwks.clear()
    from app.accounts.api import limiter
    limiter.hits.clear()
    yield
    srv.shutdown()


def test_full_round_trip_against_a_real_http_identity_provider(real_idp):
    c = web()
    r = c.get("/v1/auth/login", params={"next": "/invoices"})
    q = parse_qs(urlparse(r.headers["location"]).query)
    assert r.headers["location"].startswith(f"{Idp.base}/authorize?")
    Idp.codes["the-code"] = {"challenge": q["code_challenge"][0], "nonce": q["nonce"][0]}   # what the IdP remembers after the user signs in
    cb = c.get("/v1/auth/callback", params={"code": "the-code", "state": q["state"][0]})
    assert cb.status_code == 303 and cb.headers["location"].endswith("/#/invoices")
    assert c.get("/v1/auth/status").json() == {"enabled": True, "signed_in": True, "email": "real@example.com", "tier": "free"}
    assert c.get("/v1/account").json()["invoices"] == {"saved": 0, "limit": 0}
    # replaying the same code fails: the IdP code is spent on a different browser with no pending cookie
    stranger = web()
    assert stranger.get("/v1/auth/callback", params={"code": "the-code", "state": q["state"][0]}).headers["location"].endswith("error=failed")


def test_wrong_pkce_verifier_is_rejected_by_the_provider(real_idp):
    c = web()
    q = parse_qs(urlparse(c.get("/v1/auth/login").headers["location"]).query)
    Idp.codes["c"] = {"challenge": "not-the-challenge", "nonce": q["nonce"][0]}
    assert c.get("/v1/auth/callback", params={"code": "c", "state": q["state"][0]}).headers["location"].endswith("error=failed")
    assert "doodoc_session" not in c.cookies


def test_plain_http_identity_providers_are_refused_outside_local_development(real_idp, monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "production")
    assert oidc.load_settings() is None
