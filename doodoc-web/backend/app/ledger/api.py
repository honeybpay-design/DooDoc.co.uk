from datetime import date
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..auth import Principal, current_principal
from ..db import get_session
from ..models import AuditEvent, Transaction

router = APIRouter(prefix="/v1")


class TransactionIn(BaseModel):
    occurred_on: date
    kind: Literal["income", "expense", "transfer"]
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)  # GBP, converted to pence
    category: str | None = Field(default=None, max_length=100)
    description: str | None = Field(default=None, max_length=500)
    corrects_id: str | None = None


class TransactionOut(BaseModel):
    id: str
    occurred_on: str
    kind: str
    amount: str
    currency: str
    category: str | None
    description: str | None
    provenance: str
    corrects_id: str | None


def _out(t: Transaction) -> TransactionOut:
    return TransactionOut(id=t.id, occurred_on=t.occurred_on, kind=t.kind,
                          amount=f"{Decimal(t.amount_pence) / 100:.2f}", currency=t.currency,
                          category=t.category, description=t.description,
                          provenance=t.provenance, corrects_id=t.corrects_id)


def _same(t: Transaction, b: TransactionIn) -> bool:
    return (t.occurred_on, t.kind, t.amount_pence, t.category, t.description, t.corrects_id) == (
        b.occurred_on.isoformat(), b.kind, int(b.amount * 100), b.category, b.description,
        b.corrects_id)


def _effective(session: Session, tenant_id: str) -> list[Transaction]:
    """Ledger rows not superseded by a later correction."""
    rows = session.scalars(select(Transaction).where(Transaction.tenant_id == tenant_id)
                           .order_by(Transaction.occurred_on, Transaction.created_at)).all()
    superseded = {r.corrects_id for r in rows if r.corrects_id}
    return [r for r in rows if r.id not in superseded]


@router.post("/transactions", response_model=TransactionOut)
def create_transaction(body: TransactionIn,
                       idempotency_key: str = Header(min_length=8, max_length=100),
                       p: Principal = Depends(current_principal),
                       session: Session = Depends(get_session)):
    existing = session.scalar(select(Transaction).where(
        Transaction.tenant_id == p.tenant_id, Transaction.idempotency_key == idempotency_key))
    if existing:
        if not _same(existing, body):
            raise HTTPException(409, "Idempotency-Key reuse with a different payload")
        return _out(existing)
    if body.corrects_id:
        target = session.get(Transaction, body.corrects_id)
        if target is None or target.tenant_id != p.tenant_id:
            raise HTTPException(404, "Transaction to correct not found")
        if session.scalar(select(Transaction.id).where(
                Transaction.tenant_id == p.tenant_id, Transaction.corrects_id == body.corrects_id)):
            raise HTTPException(409, "Transaction was already corrected")
    t = Transaction(tenant_id=p.tenant_id, occurred_on=body.occurred_on.isoformat(),
                    kind=body.kind, amount_pence=int(body.amount * 100), category=body.category,
                    description=body.description, idempotency_key=idempotency_key,
                    corrects_id=body.corrects_id)
    session.add(t)
    session.flush()
    session.add(AuditEvent(tenant_id=p.tenant_id, actor=p.actor,
                           action="correct" if body.corrects_id else "create",
                           entity="transaction", entity_id=t.id,
                           detail={"corrects_id": body.corrects_id}))
    return _out(t)


@router.get("/transactions", response_model=list[TransactionOut])
def list_transactions(p: Principal = Depends(current_principal),
                      session: Session = Depends(get_session)):
    return [_out(t) for t in _effective(session, p.tenant_id)]


@router.get("/financial/summary")
def summary(p: Principal = Depends(current_principal), session: Session = Depends(get_session)):
    rows = _effective(session, p.tenant_id)
    income = sum(r.amount_pence for r in rows if r.kind == "income")
    expense = sum(r.amount_pence for r in rows if r.kind == "expense")
    gbp = lambda n: f"{Decimal(n) / 100:.2f}"  # noqa: E731
    return {"currency": "GBP", "income": gbp(income), "expenses": gbp(expense),
            "net": gbp(income - expense), "note": "Transfers are excluded from income and expenses."}
