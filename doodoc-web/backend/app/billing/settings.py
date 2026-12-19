"""Billing configuration from environment (secrets come from Key Vault via Container Apps).

Billing is enabled only when every required value is present; otherwise the API behaves as free-tier
only and paid lessons stay locked (fail closed).
  STRIPE_SECRET_KEY       restricted or secret key (sk_/rk_)
  STRIPE_WEBHOOK_SECRET   signing secret of the webhook endpoint (whsec_)
  SESSION_SECRET          random 32+ byte string used to sign the sign-in handshake cookie
  STRIPE_PRICES           JSON: {"standard:month":"price_..","standard:year":"..","pro:month":"..","pro:year":".."}
  PUBLIC_ORIGIN           e.g. https://doodoc.co.uk (used for Checkout return URLs); PUBLIC_BASE_URL is the older name
  TERMS_URL               optional; when set Checkout requires the customer to accept the Terms
"""
import json
import os
from dataclasses import dataclass

from ..config import public_origin


@dataclass(frozen=True)
class BillingSettings:
    secret_key: str
    webhook_secret: str
    session_secret: str
    prices: dict[str, str]
    base_url: str
    terms_url: str

    @property
    def tier_by_price(self) -> dict[str, str]:
        return {pid: key.split(":")[0] for key, pid in self.prices.items()}


def load_settings() -> BillingSettings | None:
    try:
        prices = json.loads(os.environ.get("STRIPE_PRICES", ""))
    except ValueError:
        return None
    s = BillingSettings(
        secret_key=os.environ.get("STRIPE_SECRET_KEY", ""),
        webhook_secret=os.environ.get("STRIPE_WEBHOOK_SECRET", ""),
        session_secret=os.environ.get("SESSION_SECRET", ""),
        prices=prices if isinstance(prices, dict) else {},
        base_url=public_origin(),
        terms_url=os.environ.get("TERMS_URL", ""),
    )
    required = (s.secret_key, s.webhook_secret, s.base_url, s.prices)
    if not all(required) or len(s.session_secret) < 32:
        return None
    return s
