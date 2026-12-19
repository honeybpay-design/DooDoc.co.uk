"""The Stripe gateway, built once from the environment. What a visitor may open is decided in app/entitlements.py, from
the subscription stored for their workspace; nothing here answers "is this person a member"."""
from .billing.settings import load_settings

_gateway = None


def get_gateway():
    global _gateway
    s = load_settings()
    if s is None:
        return None
    if _gateway is None:
        from .billing.gateway import StripeGateway
        _gateway = StripeGateway(s)
    return _gateway


def reset_for_tests() -> None:
    global _gateway
    _gateway = None
