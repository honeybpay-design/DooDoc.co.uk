"""Sign-in with Entra External ID: authorization code + PKCE, state, nonce, JWKS-verified ID token, server-side sessions."""
import base64
import hashlib
import time
from urllib.parse import parse_qs, urlparse

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from app import db
from app.accounts import api as auth_api
from app.accounts import oidc, sessions
from app.models import AuditEvent, Membership, Tenant, User, UserSession
from tests.helpers import ENV, ORIGIN, SECRET, clear_env, new_member, open_session, use_database, web

KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
ISSUER = "https://idp.test/tenant/v2.0"
DISCOVERY = {"authorization_endpoint": "https://idp.test/authorize", "token_endpoint": "https://idp.test/token",
             "jwks_uri": "https://idp.test/keys", "issuer": ISSUER}


def id_token(nonce, sub="sub-1", email="new@example.com", aud="client-1", iss=ISSUER, exp=None, key=KEY):
    now = int(time.time())
    claims = {"sub": sub, "aud": aud, "iss": iss, "iat": now, "exp": exp or now + 600, "nonce": nonce}
    if email:
        claims["email"] = email
    return jwt.encode(claims, key, algorithm="RS256", headers={"kid": "k1"})


@pytest.fixture()
def idp(monkeypatch, tmp_path):
    use_database(tmp_path, monkeypatch)
    for k, v in ENV.items():
        monkeypatch.setenv(k, v)
    auth_api.limiter.hits.clear()
    monkeypatch.setattr(oidc, "discovery", lambda s: DISCOVERY)

    class FakeJwks:
        def get_signing_key_from_jwt(self, token):
            return type("K", (), {"key": KEY.public_key()})()
    monkeypatch.setattr(oidc, "_jwks", {DISCOVERY["jwks_uri"]: FakeJwks()})
    state = {"tokens": {}, "calls": []}

    def fake_exchange(s, code, verifier):
        state["calls"].append((code, verifier))
        if code == "bad":
            raise oidc.AuthError("token endpoint answered 400")
        return {"id_token": state["make"](state["nonce"])}
    monkeypatch.setattr(oidc, "exchange_code", fake_exchange)
    state["make"] = id_token
    return state


def start(c, state, **q):
    r = c.get("/v1/auth/login", params=q)
    assert r.status_code == 302
    params = parse_qs(urlparse(r.headers["location"]).query)
    state["nonce"] = params["nonce"][0]
    return r, params


def test_sign_in_is_off_and_the_app_still_starts_when_unconfigured(monkeypatch, tmp_path):
    use_database(tmp_path, monkeypatch)
    clear_env(monkeypatch)
    c = web()
    assert c.get("/v1/health").status_code == 200
    assert c.get("/v1/auth/login").status_code == 503
    assert c.get("/v1/auth/callback", params={"code": "x", "state": "y"}).status_code == 503
    assert c.get("/v1/auth/status").json() == {"enabled": False, "signed_in": False, "email": None, "tier": "free"}


def test_partial_configuration_counts_as_unconfigured(monkeypatch, idp):
    monkeypatch.setenv("OIDC_CLIENT_SECRET", "")
    assert web().get("/v1/auth/login").status_code == 503
    monkeypatch.setenv("OIDC_CLIENT_SECRET", "x")
    monkeypatch.setenv("OIDC_AUTHORITY", "http://insecure.test/v2.0")
    assert web().get("/v1/auth/login").status_code == 503


def test_login_redirect_uses_pkce_state_and_nonce(idp):
    r, q = start(web(), idp)
    assert r.headers["location"].startswith("https://idp.test/authorize?")
    assert q["response_type"] == ["code"] and q["client_id"] == ["client-1"] and q["scope"] == ["openid profile email"]
    assert q["redirect_uri"] == [ORIGIN + "/v1/auth/callback"] and q["code_challenge_method"] == ["S256"]
    assert q["state"][0] and q["nonce"][0] and "prompt" not in q
    cookie = r.headers["set-cookie"]
    assert all(flag in cookie for flag in ("HttpOnly", "Secure", "SameSite=lax")) and "doodoc_oidc=" in cookie
    pending = oidc.unpack_pending(SECRET, r.cookies.get("doodoc_oidc"))
    assert q["code_challenge"][0] == base64.urlsafe_b64encode(hashlib.sha256(pending["verifier"].encode()).digest()).decode().rstrip("=")
    assert "client-secret" not in r.headers["location"]


def test_signup_opens_the_create_account_page(idp):
    _, q = start(web(), idp, mode="signup")
    assert q["prompt"] == ["create"]


def test_login_is_rate_limited(idp):
    c = web()
    codes = [c.get("/v1/auth/login").status_code for _ in range(22)]
    assert codes[:20] == [302] * 20 and codes[20:] == [429, 429]


def test_first_sign_in_provisions_a_personal_workspace_and_a_hardened_session(idp, caplog):
    c = web()
    _, q = start(c, idp, next="/pricing")
    with caplog.at_level("INFO", logger="doodoc.auth"):
        r = c.get("/v1/auth/callback", params={"code": "good-code", "state": q["state"][0]})
    assert r.status_code == 303 and r.headers["location"] == ORIGIN + "/#/pricing"
    cookie = [h for h in r.headers.get_list("set-cookie") if h.startswith("doodoc_session=")][0]
    assert all(flag in cookie for flag in ("HttpOnly", "Secure", "SameSite=lax"))
    token = c.cookies.get("doodoc_session")
    with open_session() as s:
        user = s.query(User).one()
        assert user.external_subject == "sub-1" and user.email == "new@example.com" and user.default_tenant_id
        assert s.query(Tenant).count() == 1 and s.query(Membership).one().role == "owner"
        assert s.query(AuditEvent).filter_by(action="provision").count() == 1
        row = s.query(UserSession).one()
        assert row.token_hash != token and row.token_hash == hashlib.sha256(token.encode()).hexdigest()   # only a hash is stored
    assert c.get("/v1/auth/status").json() == {"enabled": True, "signed_in": True, "email": "new@example.com", "tier": "free"}
    assert c.get("/v1/account").json()["email"] == "new@example.com"
    assert "good-code" not in caplog.text and token not in caplog.text and "new@example.com" not in caplog.text
    assert "auth success" in caplog.text


def test_signing_in_again_finds_the_same_workspace(idp):
    for _ in range(2):
        c = web()
        _, q = start(c, idp)
        assert c.get("/v1/auth/callback", params={"code": "c", "state": q["state"][0]}).status_code == 303
    with open_session() as s:
        assert s.query(User).count() == 1 and s.query(Tenant).count() == 1 and s.query(UserSession).count() == 2


def test_two_people_get_two_separate_workspaces(idp):
    tenants = []
    for sub, mail in (("sub-a", "a@example.com"), ("sub-b", "b@example.com")):
        idp["make"] = lambda nonce, sub=sub, mail=mail: id_token(nonce, sub=sub, email=mail)
        c = web()
        _, q = start(c, idp)
        c.get("/v1/auth/callback", params={"code": "c", "state": q["state"][0]})
        with open_session() as s:
            tenants.append(s.query(User).filter_by(external_subject=sub).one().default_tenant_id)
    assert tenants[0] != tenants[1]


@pytest.mark.parametrize("why", ["no_cookie", "wrong_state", "tampered_cookie", "expired_cookie", "idp_error", "no_code", "bad_code"])
def test_every_failure_path_signs_nobody_in_and_logs_the_reason(idp, caplog, why):
    c = web()
    r, q = start(c, idp)
    params = {"code": "c", "state": q["state"][0]}
    if why == "no_cookie":
        c.cookies.clear()
    elif why == "wrong_state":
        params["state"] = "forged"
    elif why == "tampered_cookie":
        c.cookies.set("doodoc_oidc", r.cookies.get("doodoc_oidc")[:-3] + "AAA", path="/v1/auth")
    elif why == "expired_cookie":
        pending = oidc.unpack_pending(SECRET, r.cookies.get("doodoc_oidc"))
        c.cookies.set("doodoc_oidc", oidc.pack_pending(SECRET, pending, now=time.time() - 3600), path="/v1/auth")
    elif why == "idp_error":
        params = {"error": "access_denied", "state": q["state"][0]}
    elif why == "no_code":
        params.pop("code")
    elif why == "bad_code":
        params["code"] = "bad"
    with caplog.at_level("WARNING", logger="doodoc.auth"):
        resp = c.get("/v1/auth/callback", params=params)
    assert resp.status_code == 303 and resp.headers["location"] == ORIGIN + "/#/signin?error=failed"
    assert not any(h.startswith("doodoc_session=") and "Max-Age" in h for h in resp.headers.get_list("set-cookie"))
    assert "auth failure" in caplog.text
    with open_session() as s:
        assert s.query(UserSession).count() == 0 and s.query(User).count() == 0


@pytest.mark.parametrize("flaw", ["nonce", "audience", "issuer", "expired", "signature"])
def test_a_bad_id_token_is_refused(idp, flaw, caplog):
    other = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    makers = {"nonce": lambda n: id_token("someone-elses-nonce"), "audience": lambda n: id_token(n, aud="other-app"),
              "issuer": lambda n: id_token(n, iss="https://evil.test/v2.0"), "expired": lambda n: id_token(n, exp=int(time.time()) - 3600),
              "signature": lambda n: id_token(n, key=other)}
    idp["make"] = makers[flaw]
    c = web()
    _, q = start(c, idp)
    r = c.get("/v1/auth/callback", params={"code": "c", "state": q["state"][0]})
    assert r.headers["location"].endswith("error=failed") and "doodoc_session" not in c.cookies


def test_unsigned_tokens_are_refused(idp):
    forged = jwt.encode({"sub": "x"}, key="", algorithm="none")
    idp["make"] = lambda n: forged
    c = web()
    _, q = start(c, idp)
    assert c.get("/v1/auth/callback", params={"code": "c", "state": q["state"][0]}).headers["location"].endswith("error=failed")


def test_open_redirects_are_not_possible(idp):
    c = web()
    _, q = start(c, idp, next="https://evil.test/")
    r = c.get("/v1/auth/callback", params={"code": "c", "state": q["state"][0]})
    assert r.headers["location"] == ORIGIN + "/#/account"


def test_logout_ends_the_session_on_the_server(idp):
    c = web()
    _, q = start(c, idp)
    c.get("/v1/auth/callback", params={"code": "c", "state": q["state"][0]})
    token = c.cookies.get("doodoc_session")
    assert c.get("/v1/account").status_code == 200
    assert c.post("/v1/auth/logout").status_code == 204
    replay = web(token)                       # someone who copied the old cookie
    assert replay.get("/v1/account").status_code == 401
    with open_session() as s:
        assert s.query(UserSession).count() == 0


def test_expired_and_unknown_sessions_are_rejected(idp):
    _, token = new_member()
    assert web(token).get("/v1/account").status_code == 200
    with open_session() as s:
        s.query(UserSession).update({"expires_at": sessions.datetime.now(sessions.UTC) - sessions.timedelta(minutes=1)})
        s.commit()
    assert web(token).get("/v1/account").status_code == 401
    assert web("garbage").get("/v1/account").status_code == 401
    assert web().get("/v1/account").status_code == 401


def test_active_sessions_slide_forward(idp):
    _, token = new_member()
    with open_session() as s:
        s.query(UserSession).update({"expires_at": sessions.datetime.now(sessions.UTC) + sessions.timedelta(days=5)})
        s.commit()
    web(token).get("/v1/account")
    with open_session() as s:
        left = sessions.aware(s.query(UserSession).one().expires_at) - sessions.datetime.now(sessions.UTC)
        assert left > sessions.timedelta(days=29)


def test_cross_site_posts_are_refused_but_our_own_origin_works(idp):
    _, token = new_member()
    c = web(token)
    assert c.post("/v1/auth/logout", headers={"Origin": "https://evil.test"}).status_code == 403
    assert c.post("/v1/auth/logout", headers={"Origin": ORIGIN}).status_code == 204
    assert c.post("/v1/auth/logout", headers={"Origin": "https://www.doodoc.test"}).status_code == 204


def test_dev_tenant_header_is_ignored_outside_local(idp, monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "prod")
    c = web()
    assert c.get("/v1/transactions", headers={"X-Dev-Tenant": "t1"}).status_code == 401


def test_callback_urls_are_masked_in_access_logs():
    from app.logsafe import redact
    assert redact("GET /v1/auth/callback?code=abc123&state=xyz HTTP/1.1") == "GET /v1/auth/callback?code=[redacted]&state=[redacted] HTTP/1.1"


def test_reauth_asks_the_provider_for_the_password_again(idp):
    _, q = start(web(), idp, reauth="1", next="/account")
    assert q["prompt"] == ["login"]
    _, q = start(web(), idp, mode="signup", reauth="1")
    assert q["prompt"] == ["login"]      # re-checking a signed-in member never opens the create-account page


def test_signing_in_again_in_the_same_browser_replaces_its_old_session(idp):
    c = web()
    _, q = start(c, idp)
    c.get("/v1/auth/callback", params={"code": "c", "state": q["state"][0]})
    old = c.cookies.get("doodoc_session")
    _, q = start(c, idp, reauth="1")
    assert c.get("/v1/auth/callback", params={"code": "c", "state": q["state"][0]}).status_code == 303
    new = c.cookies.get("doodoc_session")
    assert new != old
    with open_session() as s:
        assert s.query(UserSession).count() == 1      # the old session is gone, not left valid for 30 days
    assert web(old).get("/v1/auth/status").json()["signed_in"] is False and web(new).get("/v1/auth/status").json()["signed_in"] is True


def test_security_events_are_logged_without_personal_details(idp, caplog):
    c = web()
    _, q = start(c, idp)
    with caplog.at_level("INFO", logger="doodoc.security"):
        c.get("/v1/auth/callback", params={"code": "bad", "state": q["state"][0]})       # provider refuses the code
        _, q = start(c, idp)
        c.get("/v1/auth/callback", params={"code": "good", "state": q["state"][0]})
        web("not-a-real-session").get("/v1/account")                                       # a cookie we do not know
    text = caplog.text
    assert "SECURITY event=login_failed" in text and "SECURITY event=login_ok" in text and "SECURITY event=session_rejected" in text
    assert "new@example.com" not in text and "good" not in text.replace("login_ok", "")


def test_rate_limit_hits_are_logged_once_per_window(idp, caplog):
    c = web()
    with caplog.at_level("WARNING", logger="doodoc.security"):
        for _ in range(30):
            c.get("/v1/auth/login")
    assert caplog.text.count("SECURITY event=rate_limited limiter=auth") == 1


def test_security_log_cannot_carry_free_text():
    from app import security_log
    import logging
    records = []

    class H(logging.Handler):
        def emit(self, r): records.append(r.getMessage())
    h = H(); security_log.log.addHandler(h)
    try:
        security_log.event("x y\nz", who="a b@c.com\nforged line", n=5)
    finally:
        security_log.log.removeHandler(h)
    assert records == ["SECURITY event=xyz who=abc.comforgedline n=5"] and "\n" not in records[0] and "@" not in records[0]
