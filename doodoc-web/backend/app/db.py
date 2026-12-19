from collections.abc import Iterator

from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from .config import get_settings


class Base(DeclarativeBase):
    pass


_engine = None
_sessionmaker = None


@event.listens_for(Session, "after_begin")
def _rebind_tenant(session: Session, transaction, connection) -> None:
    """set_config(..., true) lasts one transaction, so every new transaction of a tenant-bound session sets it again."""
    tenant = session.info.get("tenant_id")
    if tenant and connection.dialect.name == "postgresql":
        connection.execute(text("SELECT set_config('app.tenant_id', :t, true)"), {"t": tenant})


def get_engine():
    global _engine, _sessionmaker
    if _engine is None:
        _engine = create_engine(get_settings().database_url, future=True, pool_pre_ping=True)
        _sessionmaker = sessionmaker(_engine, expire_on_commit=False)
    return _engine


def reset_engine() -> None:
    """Test hook: drop the cached engine so a new DATABASE_URL takes effect."""
    global _engine, _sessionmaker
    if _engine is not None:
        _engine.dispose()
    _engine = _sessionmaker = None


def set_tenant(session: Session, tenant_id: str) -> None:
    """Bind the tenant to the transaction so PostgreSQL row-level policies apply."""
    session.info["tenant_id"] = tenant_id
    if session.get_bind().dialect.name == "postgresql":
        session.execute(text("SELECT set_config('app.tenant_id', :t, true)"), {"t": tenant_id})


def open_session() -> Session:
    """A session outside the request dependency system (for code that must not touch the database unless it has to)."""
    get_engine()
    return _sessionmaker()


def get_session() -> Iterator[Session]:
    try:
        get_engine()
    except RuntimeError:  # no database configured for this environment: fail clean instead of a 500
        from fastapi import HTTPException
        raise HTTPException(503, "This feature is not available yet.") from None
    with _sessionmaker() as session:
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
