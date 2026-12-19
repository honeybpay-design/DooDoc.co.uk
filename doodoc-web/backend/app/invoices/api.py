"""Saved invoices (a paid feature). Every row belongs to one workspace; PostgreSQL row-level security means a query that
somehow forgot its tenant filter would still return nothing of anyone else's.

Free   cannot save: create, edit and change-status answer 402. A member whose plan has lapsed can still list, read and
       delete what they saved (their own data is never held back), but not add or change anything.
Plus   up to PLUS_INVOICE_LIMIT saved invoices; Pro has no limit.
"""
import json
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import entitlements
from ..auth import Principal, current_principal
from ..db import get_session
from ..models import AuditEvent, Invoice

router = APIRouter(prefix="/v1/invoices")
MAX_DATA_BYTES = 100_000
HARD_CAP = 5000   # even "unlimited" has a ceiling, so one account cannot fill the database


class InvoiceIn(BaseModel):
    number: str = Field(min_length=1, max_length=60)
    client_name: str = Field(default="", max_length=200)
    status: Literal["draft", "sent", "paid"] = "draft"
    total: Decimal = Field(default=Decimal("0"), ge=0, le=Decimal("1000000000"), max_digits=14, decimal_places=2)
    data: dict   # everything the invoice builder needs to reopen this invoice


class StatusIn(BaseModel):
    status: Literal["draft", "sent", "paid"]


def _summary(i: Invoice) -> dict:
    return {"id": i.id, "number": i.number, "client_name": i.client_name, "status": i.status,
            "total": f"{Decimal(i.total_pence) / 100:.2f}", "currency": i.currency,
            "created_at": i.created_at.isoformat(), "updated_at": i.updated_at.isoformat()}


def _full(i: Invoice) -> dict:
    return {**_summary(i), "data": i.data}


def _check_size(body: InvoiceIn) -> None:
    if len(json.dumps(body.data)) > MAX_DATA_BYTES:
        raise HTTPException(413, "This invoice is too large to save.")


def _tier(p: Principal, db: Session) -> str:
    return entitlements.tier_for_tenant(db, p.tenant_id)


def _own(db: Session, p: Principal, invoice_id: str) -> Invoice:
    row = db.get(Invoice, invoice_id)
    if row is None or row.tenant_id != p.tenant_id:   # the tenant check is in addition to row-level security, not instead of it
        raise HTTPException(404, "Invoice not found")
    return row


def _audit(db: Session, p: Principal, action: str, invoice_id: str, **detail) -> None:
    db.add(AuditEvent(tenant_id=p.tenant_id, actor=p.actor, action=action, entity="invoice", entity_id=invoice_id, detail=detail or None))


@router.get("")
def list_invoices(p: Principal = Depends(current_principal), db: Session = Depends(get_session)):
    tier = _tier(p, db)
    rows = db.scalars(select(Invoice).where(Invoice.tenant_id == p.tenant_id).order_by(Invoice.updated_at.desc()).limit(HARD_CAP)).all()
    return {"tier": tier, "limit": entitlements.invoice_limit(tier), "can_save": tier != "free",
            "invoices": [_summary(r) for r in rows]}


@router.post("", status_code=201)
def create_invoice(body: InvoiceIn, p: Principal = Depends(current_principal), db: Session = Depends(get_session)):
    tier = _tier(p, db)
    entitlements.require(tier, "standard", "Saving invoices")
    _check_size(body)
    limit = entitlements.invoice_limit(tier)
    count = db.scalar(select(func.count()).select_from(Invoice).where(Invoice.tenant_id == p.tenant_id)) or 0
    if count >= (limit if limit is not None else HARD_CAP):
        raise HTTPException(402, {"message": f"Your plan includes {limit} saved invoices. Delete one, or upgrade to Pro for unlimited.",
                                  "tier_required": "pro", "limit": limit})
    row = Invoice(tenant_id=p.tenant_id, number=body.number, client_name=body.client_name, status=body.status,
                  total_pence=int(body.total * 100), data=body.data)
    db.add(row)
    db.flush()
    _audit(db, p, "create", row.id)
    return _full(row)


@router.get("/{invoice_id}")
def get_invoice(invoice_id: str, p: Principal = Depends(current_principal), db: Session = Depends(get_session)):
    return _full(_own(db, p, invoice_id))


@router.put("/{invoice_id}")
def update_invoice(invoice_id: str, body: InvoiceIn, p: Principal = Depends(current_principal), db: Session = Depends(get_session)):
    entitlements.require(_tier(p, db), "standard", "Editing saved invoices")
    _check_size(body)
    row = _own(db, p, invoice_id)
    row.number, row.client_name, row.status = body.number, body.client_name, body.status
    row.total_pence, row.data = int(body.total * 100), body.data
    _audit(db, p, "update", row.id)
    return _full(row)


@router.patch("/{invoice_id}/status")
def set_status(invoice_id: str, body: StatusIn, p: Principal = Depends(current_principal), db: Session = Depends(get_session)):
    entitlements.require(_tier(p, db), "standard", "Marking invoices as sent or paid")
    row = _own(db, p, invoice_id)
    row.status = body.status
    row.data = {**row.data, "status": body.status}
    _audit(db, p, "status", row.id, status=body.status)
    return _summary(row)


@router.delete("/{invoice_id}", status_code=204)
def delete_invoice(invoice_id: str, p: Principal = Depends(current_principal), db: Session = Depends(get_session)):
    row = _own(db, p, invoice_id)
    db.delete(row)
    _audit(db, p, "delete", invoice_id)
