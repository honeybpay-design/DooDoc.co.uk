import httpx, pytest
from urllib.parse import parse_qs
from hmrc import HmrcClient, HmrcError

def make(handler, clock=None):
    kw = {"clock": clock} if clock else {}
    return HmrcClient("id", "secret", transport=httpx.MockTransport(handler), **kw)

def ok_handler(calls):
    def h(req):
        calls.append(req)
        if req.url.path == "/oauth/token":
            return httpx.Response(200, json={"access_token": "tok", "token_type": "bearer",
                                             "expires_in": 14400, "scope": "hello"})
        return httpx.Response(200, json={"message": "Hello Application"})
    return h

def test_token_request_uses_body_params():
    calls = []
    make(ok_handler(calls)).hello_application()
    form = parse_qs(calls[0].content.decode())
    assert form["grant_type"] == ["client_credentials"]
    assert form["scope"] == ["hello"] and form["client_id"] == ["id"]

def test_hello_sends_bearer_and_accept():
    calls = []
    out = make(ok_handler(calls)).hello_application()
    assert out == {"message": "Hello Application"}
    req = calls[1]
    assert req.headers["Authorization"] == "Bearer tok"
    assert req.headers["Accept"] == "application/vnd.hmrc.1.0+json"

def test_token_cached_then_refreshed():
    calls, now = [], [1000.0]
    c = make(ok_handler(calls), clock=lambda: now[0])
    c.hello_application(); c.hello_application()
    assert sum(r.url.path == "/oauth/token" for r in calls) == 1
    now[0] += 14400
    c.hello_application()
    assert sum(r.url.path == "/oauth/token" for r in calls) == 2

def test_invalid_client_raises():
    def h(req):
        return httpx.Response(401, json={"code": "invalid_client", "message": "invalid client id or secret"})
    with pytest.raises(HmrcError) as e:
        make(h).hello_application()
    assert e.value.status == 401

def test_missing_credentials():
    with pytest.raises(ValueError):
        HmrcClient("", "")
