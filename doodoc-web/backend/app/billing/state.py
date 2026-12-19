"""Turn a Stripe subscription (SDK object or plain dict) into the few facts DooDoc stores."""
from datetime import UTC, datetime


def dig(obj, *path):
    """obj[a][b]... for plain dicts and Stripe SDK objects alike; None if any step is missing."""
    for key in path:
        try:
            obj = obj[key]
        except (KeyError, IndexError, TypeError):
            return None
    return obj


def normalize(sub, prices: dict[str, str]) -> dict:
    """plan is None when the subscription is not for one of our allow-listed prices (then it must be ignored)."""
    price_id = dig(sub, "items", "data", 0, "price", "id")
    key = next((k for k, pid in prices.items() if pid == price_id), None)
    end = dig(sub, "current_period_end") or dig(sub, "items", "data", 0, "current_period_end")
    return {
        "id": dig(sub, "id"), "customer": dig(sub, "customer"), "status": dig(sub, "status") or "",
        "plan": key.split(":")[0] if key else None, "interval": key.split(":")[1] if key else None,
        "current_period_end": datetime.fromtimestamp(end, UTC) if end else None,
        "cancel_at_period_end": bool(dig(sub, "cancel_at_period_end")),
        "tenant_id": dig(sub, "metadata", "tenant_id"),
    }
