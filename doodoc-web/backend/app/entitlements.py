"""What a workspace may do, derived from its stored subscription. The server is the only judge: the frontend's locks
are cosmetic, and every API route that gives paid content or features goes through here.

Plans (owner-set): Free, Plus (internal key "standard") and Pro.
  Free  calculators, money tools, 2 free lessons, invoice builder without saving
  Plus  all 9 lessons, saved invoices (up to PLUS_INVOICE_LIMIT)
  Pro   everything, unlimited saved invoices

Access follows the subscription row that Stripe webhooks keep up to date:
  active / trialing                        the plan
  past_due (a payment failed)              the plan until the end of the period already paid for, then free
  cancelled by the member                  the plan until the end of the period already paid for (Stripe keeps the status
                                           "active" with cancel_at_period_end until then), then free
  anything else (canceled, unpaid, ...)    free
"""
import logging
from dataclasses import dataclass
from datetime import UTC, datetime

from fastapi import HTTPException, Request
from sqlalchemy.orm import Session

from .accounts import sessions
from .db import open_session, set_tenant
from .models import Subscription, User

log = logging.getLogger("doodoc.entitlements")

ORDER = {"free": 0, "standard": 1, "pro": 2}
PLUS_INVOICE_LIMIT = 30          # owner-confirmed 2026-12-19: saved invoices included in Plus (Pro is unlimited)
INVOICE_LIMIT: dict[str, int | None] = {"free": 0, "standard": PLUS_INVOICE_LIMIT, "pro": None}


def tier_of(sub: Subscription | None, now: datetime | None = None) -> str:
    if sub is None or sub.plan not in ORDER:
        return "free"
    now = now or datetime.now(UTC)
    end = sessions.aware(sub.current_period_end) if sub.current_period_end else None
    if sub.status in ("active", "trialing"):
        if sub.cancel_at_period_end and end is not None and now >= end:
            return "free"   # the webhook that closes the subscription is late; the paid period is over
        return sub.plan
    if sub.status == "past_due" and end is not None and now < end:
        return sub.plan
    return "free"


def tier_for_tenant(db: Session, tenant_id: str) -> str:
    return tier_of(db.get(Subscription, tenant_id))


@dataclass(frozen=True)
class Identity:
    signed_in: bool = False
    email: str | None = None
    tier: str = "free"


def identify(request: Request) -> Identity:
    """Who is asking and what they have paid for. A visitor, an expired session or a database problem all give the
    free identity (fail closed); the database is not touched at all when there is no session cookie."""
    token = request.cookies.get(sessions.COOKIE)
    if not token:
        return Identity()
    try:
        with open_session() as db:
            found = sessions.lookup(db, token)
            if found is None:
                return Identity()
            user = db.get(User, found.user_id)
            set_tenant(db, found.tenant_id)
            who = Identity(True, user.email if user else None, tier_for_tenant(db, found.tenant_id))
            db.commit()   # keeps the sliding session expiry
            return who
    except Exception as e:
        log.warning("identity lookup failed (%s); treating the visitor as free", type(e).__name__)
        return Identity()


def current_tier(request: Request) -> str:
    return identify(request).tier


def require(tier: str, needed: str, what: str) -> None:
    """402 when the caller's tier is below `needed`; the body names the plan that unlocks it."""
    if ORDER[tier] < ORDER[needed]:
        raise HTTPException(402, {"message": f"{what} needs a paid membership.", "tier_required": needed})


def invoice_limit(tier: str) -> int | None:
    return INVOICE_LIMIT[tier]
