"""Tenant resolution. Fails closed.

Production identity is Entra External ID (JWT validation is not wired yet), so outside
ENVIRONMENT=local every request is rejected rather than trusting a client-supplied tenant.
"""
from dataclasses import dataclass

from fastapi import Depends, Header, HTTPException
from sqlalchemy.orm import Session

from .config import is_local_environment
from .db import get_session, set_tenant
from .models import Tenant


@dataclass(frozen=True)
class Principal:
    tenant_id: str
    actor: str


def _require_auth_configured() -> None:
    # Runs before get_session is resolved, so an unconfigured environment answers 401, not a DB 500.
    if not is_local_environment():
        raise HTTPException(401, "Authentication not configured for this environment")


def current_principal(
    _gate: None = Depends(_require_auth_configured),
    x_dev_tenant: str | None = Header(default=None),
    x_dev_user: str = Header(default="dev-user"),
    session: Session = Depends(get_session),
) -> Principal:
    if not x_dev_tenant:
        raise HTTPException(401, "Missing tenant")
    if session.get(Tenant, x_dev_tenant) is None:
        session.add(Tenant(id=x_dev_tenant, name=f"local-{x_dev_tenant[:8]}"))
        session.flush()
    set_tenant(session, x_dev_tenant)
    return Principal(tenant_id=x_dev_tenant, actor=x_dev_user)
