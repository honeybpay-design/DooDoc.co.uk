"""Who is asking, and which workspace they are in. Fails closed.

Members sign in through Microsoft Entra External ID (app/accounts). The browser then holds a session cookie, the
session names a user and a workspace (tenant), and every query for tenant-owned data runs with that tenant bound to the
database transaction, so PostgreSQL row-level security answers for nobody else's rows.

Outside ENVIRONMENT=local a request with no valid session is rejected; the X-Dev-Tenant shortcut exists only locally.
"""
from dataclasses import dataclass

from fastapi import Depends, Header, HTTPException, Request
from sqlalchemy.orm import Session

from . import security_log
from .accounts import sessions
from .config import is_local_environment
from .db import get_session, set_tenant
from .models import Tenant, User


@dataclass(frozen=True)
class Principal:
    tenant_id: str
    actor: str
    user_id: str | None = None
    email: str | None = None


def _gate(request: Request, x_dev_tenant: str | None = Header(default=None)) -> None:
    # Runs before get_session is resolved, so a visitor with no session gets 401, never a database error.
    if is_local_environment() and x_dev_tenant:
        return
    if not request.cookies.get(sessions.COOKIE):
        raise HTTPException(401, "Please sign in.")


def current_principal(
    request: Request,
    _gate: None = Depends(_gate),
    x_dev_tenant: str | None = Header(default=None),
    x_dev_user: str = Header(default="dev-user"),
    session: Session = Depends(get_session),
) -> Principal:
    if is_local_environment() and x_dev_tenant:
        if session.get(Tenant, x_dev_tenant) is None:
            set_tenant(session, x_dev_tenant)
            session.add(Tenant(id=x_dev_tenant, name=f"local-{x_dev_tenant[:8]}"))
            session.flush()
        set_tenant(session, x_dev_tenant)
        return Principal(tenant_id=x_dev_tenant, actor=x_dev_user)
    found = sessions.lookup(session, request.cookies.get(sessions.COOKIE))
    if found is None:
        security_log.event("session_rejected")   # a cookie was sent (the gate checked) but it is unknown or expired
        raise HTTPException(401, "Please sign in.")
    set_tenant(session, found.tenant_id)
    user = session.get(User, found.user_id)
    return Principal(tenant_id=found.tenant_id, actor=found.user_id, user_id=found.user_id, email=user.email if user else None)
