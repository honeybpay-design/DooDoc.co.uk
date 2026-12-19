"""Server-side sessions. The browser holds an unguessable random token in an HttpOnly, Secure, SameSite=Lax cookie;
the database holds only its SHA-256, so a database leak cannot be replayed as a login."""
import hashlib
import secrets
from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from ..models import UserSession

COOKIE = "doodoc_session"
LIFETIME = timedelta(days=30)
RENEW_AFTER = timedelta(days=1)   # sliding expiry: an active member stays signed in, an idle session lapses after 30 days


def aware(dt: datetime) -> datetime:
    """SQLite hands back naive datetimes; PostgreSQL hands back aware ones. Treat naive as UTC."""
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def create(db: Session, user_id: str, tenant_id: str) -> str:
    token = secrets.token_urlsafe(32)
    db.add(UserSession(token_hash=_hash(token), user_id=user_id, tenant_id=tenant_id, expires_at=datetime.now(UTC) + LIFETIME))
    return token


def lookup(db: Session, token: str | None) -> UserSession | None:
    """The live session for this cookie value, or None. Extends the session when it has been used for a day."""
    if not token or len(token) > 200:
        return None
    row = db.get(UserSession, _hash(token))
    now = datetime.now(UTC)
    if row is None or aware(row.expires_at) <= now:
        return None
    if aware(row.expires_at) - now < LIFETIME - RENEW_AFTER:
        row.expires_at = now + LIFETIME
    return row


def end(db: Session, token: str | None) -> None:
    row = db.get(UserSession, _hash(token)) if token else None
    if row is not None:
        db.delete(row)


def set_cookie(resp, token: str) -> None:
    resp.set_cookie(COOKIE, token, max_age=int(LIFETIME.total_seconds()), httponly=True, secure=True, samesite="lax", path="/")


def clear_cookie(resp) -> None:
    resp.delete_cookie(COOKIE, httponly=True, secure=True, samesite="lax", path="/")
