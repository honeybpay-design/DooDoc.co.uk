"""First sign-in: make the user and their personal workspace. Later sign-ins find them again by the identity provider's `sub`."""
import logging
import uuid

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..db import set_tenant
from ..models import AuditEvent, Membership, Tenant, User

log = logging.getLogger("doodoc.auth")


def user_and_workspace(db: Session, subject: str, email: str | None) -> tuple[User, str]:
    user = db.scalar(select(User).where(User.external_subject == subject))
    if user is not None and user.default_tenant_id:
        if email and user.email != email:
            user.email = email
        return user, user.default_tenant_id
    tenant = Tenant(id=str(uuid.uuid4()), name="Personal workspace")   # id chosen now: the policy needs it before the first write
    set_tenant(db, tenant.id)      # row-level security: the new workspace may be written only once it is the current one
    db.add(tenant)
    db.flush()
    if user is None:
        user = User(external_subject=subject, email=email)
        db.add(user)
    user.default_tenant_id = tenant.id
    try:
        db.flush()
    except IntegrityError:         # two first sign-ins at once: the other one won; use their account
        db.rollback()
        user = db.scalar(select(User).where(User.external_subject == subject))
        if user is None or not user.default_tenant_id:
            raise
        return user, user.default_tenant_id
    db.add(Membership(tenant_id=tenant.id, user_id=user.id, role="owner"))
    db.add(AuditEvent(tenant_id=tenant.id, actor=user.id, action="provision", entity="workspace", entity_id=tenant.id))
    log.info("workspace provisioned for a new member")
    return user, tenant.id
