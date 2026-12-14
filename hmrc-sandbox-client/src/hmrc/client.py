import os
import time
import httpx

DEFAULT_BASE_URL = "https://test-api.service.hmrc.gov.uk"
ACCEPT = "application/vnd.hmrc.1.0+json"


class HmrcError(Exception):
    def __init__(self, status: int, body: str):
        super().__init__(f"HMRC error {status}: {body}")
        self.status, self.body = status, body


class HmrcClient:
    """Application-restricted client using OAuth2 client_credentials."""

    def __init__(self, client_id, client_secret, base_url=None, transport=None, clock=time.time):
        if not client_id or not client_secret:
            raise ValueError("client_id and client_secret are required")
        self.client_id, self.client_secret = client_id, client_secret
        self.base_url = (base_url or DEFAULT_BASE_URL).rstrip("/")
        self._http = httpx.Client(timeout=15, transport=transport)
        self._clock = clock
        self._tokens = {}  # scope -> (token, expires_at)

    @classmethod
    def from_env(cls, **kw):
        return cls(os.environ.get("HMRC_CLIENT_ID"), os.environ.get("HMRC_CLIENT_SECRET"),
                   os.environ.get("HMRC_BASE_URL"), **kw)

    def _check(self, r):
        if r.status_code >= 400:
            raise HmrcError(r.status_code, r.text)
        return r.json()

    def get_token(self, scope=""):
        tok = self._tokens.get(scope)
        if tok and self._clock() < tok[1] - 60:
            return tok[0]
        data = {"client_id": self.client_id, "client_secret": self.client_secret,
                "grant_type": "client_credentials"}
        if scope:
            data["scope"] = scope
        body = self._check(self._http.post(f"{self.base_url}/oauth/token", data=data))
        self._tokens[scope] = (body["access_token"], self._clock() + body["expires_in"])
        return body["access_token"]

    def hello_application(self):
        r = self._http.get(f"{self.base_url}/hello/application",
                           headers={"Accept": ACCEPT,
                                    "Authorization": f"Bearer {self.get_token('hello')}"})
        return self._check(r)
