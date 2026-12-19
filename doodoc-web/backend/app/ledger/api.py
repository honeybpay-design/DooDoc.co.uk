from datetime import date
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import entitlements
from ..auth import Principal, current_principal
from ..db import get_session
from ..models import AuditEvent, Transaction
from . import importer, insights

router = APIRouter(prefix="/v1")
HARD_CAP = 50_000   # transactions per workspace, so one account cannot fill the database
MAX_CSV_CHARS = 1_000_000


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
    entitlements.require(entitlements.tier_for_tenant(session, p.tenant_id), "standard", "Recording income and spending")
    existing = session.scalar(select(Transaction).where(
        Transaction.tenant_id == p.tenant_id, Transaction.idempotency_key == idempotency_key))
    if existing:
        if not _same(existing, body):
            raise HTTPException(409, "Idempotency-Key reuse with a different payload")
        return _out(existing)
    if not body.corrects_id and _count(session, p.tenant_id) >= HARD_CAP:
        raise HTTPException(413, "This workspace has reached its limit of recorded transactions.")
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


def _count(session: Session, tenant_id: str) -> int:
    return session.scalar(select(func.count()).select_from(Transaction).where(Transaction.tenant_id == tenant_id)) or 0


@router.get("/transactions", response_model=list[TransactionOut])
def list_transactions(month: str | None = Query(default=None, pattern=r"^\d{4}-\d{2}$"),
                      p: Principal = Depends(current_principal), session: Session = Depends(get_session)):
    rows = _effective(session, p.tenant_id)
    if month:
        rows = [r for r in rows if r.occurred_on.startswith(month + "-")]
    return [_out(t) for t in rows]


class ImportIn(BaseModel):
    csv: str = Field(max_length=MAX_CSV_CHARS)
    dry_run: bool = False   # true: read the file and report what would happen, store nothing


@router.post("/transactions/import")
def import_transactions(body: ImportIn, p: Principal = Depends(current_principal), session: Session = Depends(get_session)):
    """Bank-statement CSV. Rows already imported before (same date, amount and description) are skipped, so uploading an
    overlapping or repeated statement never doubles anything."""
    entitlements.require(entitlements.tier_for_tenant(session, p.tenant_id), "standard", "Importing a bank statement")
    try:
        parsed = importer.parse(body.csv)
    except importer.CsvProblem as e:
        raise HTTPException(422, str(e)) from None
    known = set(session.scalars(select(Transaction.source_hash).where(
        Transaction.tenant_id == p.tenant_id, Transaction.source_hash.is_not(None))).all())
    fresh = [r for r in parsed.rows if r.source_hash not in known]
    room = HARD_CAP - _count(session, p.tenant_id)
    if len(fresh) > room:
        raise HTTPException(413, "This would take the workspace over its limit of recorded transactions.")
    result = {"imported": len(fresh), "duplicates": len(parsed.rows) - len(fresh), "skipped": parsed.skipped_count,
              "skipped_lines": parsed.skipped, "dry_run": body.dry_run,
              "income": insights.gbp(sum(r.amount_pence for r in fresh if r.kind == "income")),
              "expenses": insights.gbp(sum(r.amount_pence for r in fresh if r.kind == "expense")),
              "sample": [{"date": r.occurred_on, "description": r.description, "kind": r.kind, "category": r.category,
                          "amount": insights.gbp(r.amount_pence)} for r in fresh[:5]]}
    if body.dry_run or not fresh:
        return result
    for r in fresh:
        session.add(Transaction(tenant_id=p.tenant_id, occurred_on=r.occurred_on, kind=r.kind, amount_pence=r.amount_pence,
                                category=r.category, description=r.description or None, provenance="bank_import",
                                source_hash=r.source_hash))
    session.add(AuditEvent(tenant_id=p.tenant_id, actor=p.actor, action="import", entity="transaction", entity_id="bulk-import",
                           detail={"imported": len(fresh), "duplicates": result["duplicates"], "skipped": parsed.skipped_count}))
    return result


@router.get("/financial/monthly")
def monthly(month: str | None = Query(default=None, pattern=r"^\d{4}-\d{2}$"),
            p: Principal = Depends(current_principal), session: Session = Depends(get_session)):
    """This month against last month, by category, with plain-language alerts. A paid feature."""
    entitlements.require(entitlements.tier_for_tenant(session, p.tenant_id), "standard", "The monthly summary")
    today = date.today()
    try:
        return {**insights.build(_effective(session, p.tenant_id), month or today.strftime("%Y-%m"), today),
                "categories_suggested": {"expense": insights.EXPENSE_CATEGORIES, "income": insights.INCOME_CATEGORIES}}
    except ValueError as e:
        raise HTTPException(422, str(e)) from None


@router.get("/financial/summary")
def summary(p: Principal = Depends(current_principal), session: Session = Depends(get_session)):
    rows = _effective(session, p.tenant_id)
    income = sum(r.amount_pence for r in rows if r.kind == "income")
    expense = sum(r.amount_pence for r in rows if r.kind == "expense")
    gbp = lambda n: f"{Decimal(n) / 100:.2f}"  # noqa: E731
    return {"currency": "GBP", "income": gbp(income), "expenses": gbp(expense),
            "net": gbp(income - expense), "note": "Transfers are excluded from income and expenses."}
