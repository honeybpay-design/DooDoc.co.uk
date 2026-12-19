"""The member's control over their own data: download it, erase it, or delete the account. Needs a signed-in session.

Download   works on any plan, including a lapsed one: your data is never held back.
Erase      removes everything the member put in (income and spending, saved invoices, documents and the records that
           point at them) and keeps the account and the membership.
Delete     does the same, then removes the sign-in session, the workspace membership and the user record. Before anything
           is deleted the paid membership is cancelled with Stripe, immediately; if that fails nothing is deleted, so a
           deleted account can never go on being charged.

What stays after a deletion, on purpose: the Stripe customer and subscription ids and the workspace row they hang on
(renamed "Deleted workspace"), because tax and consumer law oblige us to keep payment and consent records for 6 years. They
hold no income, spending, invoice or document content. The sign-in identity at Microsoft Entra is outside this database.
"""
import csv
import io
import logging
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.orm import Session

from .. import membership, security_log
from ..auth import Principal, current_principal
from ..db import get_session
from ..models import (AuditEvent, BillingCustomer, Document, EvidenceLink, ExtractedField, Invoice, Membership, Subscription, Tenant,
                      TaxCalculation, Transaction, User, UserSession)
from ..billing.mailer import load_mailer
from ..ratelimit import RateLimiter
from . import sessions

log = logging.getLogger("doodoc.account")
router = APIRouter(prefix="/v1/account")
limiter = RateLimiter(limit=6, window_seconds=60, name="data")
CONFIRM_WORD = "DELETE"
ENDED = ("canceled", "incomplete_expired")   # Stripe subscription states that cannot bill again
RECENT_SIGN_IN = timedelta(minutes=10)       # download, erase and delete need a sign-in this fresh (a stolen session is not enough)


class Confirm(BaseModel):
    confirm: str = ""


def _confirmed(body: Confirm) -> None:
    if body.confirm.strip() != CONFIRM_WORD:
        raise HTTPException(400, f"Type {CONFIRM_WORD} to confirm.")


def _member(p: Principal) -> str:
    if not p.user_id:
        raise HTTPException(400, "This is only available to signed-in members.")
    return p.user_id


def _age(request: Request, db: Session) -> timedelta | None:
    """How long ago this browser signed in. A session row is created at each sign-in and only its expiry slides, so its
    creation time is the time of the last sign-in."""
    row = sessions.lookup(db, request.cookies.get(sessions.COOKIE))
    return None if row is None else datetime.now(UTC) - sessions.aware(row.created_at)


def _recent(request: Request, db: Session, action: str) -> None:
    age = _age(request, db)
    if age is None or age > RECENT_SIGN_IN:
        security_log.event("reauth_required", action=action)
        raise HTTPException(403, {"code": "reauth_required",
                                  "message": "For your security, please sign in again before doing this."})


def _notify(email: str | None, subject: str, what: str) -> None:
    """Tell the member that something sensitive happened to their account, so a takeover cannot stay quiet. Best effort:
    a mail problem must never undo or block the action, and the address is never logged."""
    mailer = load_mailer()
    if mailer is None or not email:
        log.warning("account notice not sent: no mailer or no address")
        return
    when = datetime.now(UTC).strftime("%d %B %Y at %H:%M UTC")
    body = (f"{what} on {when}.\n\nIf this was you, there is nothing to do.\n\nIf it was not you, someone may have access to "
            "your account. Sign in and change your password with your sign-in provider, then email us straight away so we can help.\n")
    try:
        mailer.send(email, subject, body)
    except Exception as e:
        log.error("account notice email failed: %s", type(e).__name__)


@router.get("/recent-sign-in")
def recent_sign_in(request: Request, p: Principal = Depends(current_principal), db: Session = Depends(get_session)):
    """Lets the page ask before it offers a sensitive action, so the member is sent to sign in again instead of meeting an error."""
    _member(p)
    age = _age(request, db)
    left = 0 if age is None else max(0, int((RECENT_SIGN_IN - age).total_seconds()))
    return {"recent": left > 0, "valid_for_seconds": left}


def _pounds(pence: int) -> str:
    return f"{Decimal(pence) / 100:.2f}"


def _safe_cell(text: str | None) -> str:
    """Spreadsheet programs run cells that start with = + - @ as formulas. Imported bank descriptions are untrusted text."""
    t = text or ""
    return "'" + t if t[:1] in ("=", "+", "-", "@", "\t", "\r") else t


@router.get("/export")
def export_all(request: Request, p: Principal = Depends(current_principal), db: Session = Depends(get_session)):
    """Everything we hold that you put in, as one JSON file."""
    limiter.check(p.tenant_id)
    user = db.get(User, _member(p))
    _recent(request, db, "export")
    rows = db.scalars(select(Transaction).where(Transaction.tenant_id == p.tenant_id).order_by(Transaction.occurred_on, Transaction.created_at)).all()
    superseded = {r.corrects_id for r in rows if r.corrects_id}
    invoices = db.scalars(select(Invoice).where(Invoice.tenant_id == p.tenant_id).order_by(Invoice.created_at)).all()
    sub = db.get(Subscription, p.tenant_id)
    body = {
        "exported_at": datetime.now(UTC).isoformat(),
        "about": "Everything DooDoc holds that you entered, plus your account and membership details. Amounts are in pounds.",
        "account": {"email": user.email if user else None, "created_at": user.created_at.isoformat() if user else None},
        "membership": None if sub is None else {"plan": sub.plan, "interval": sub.interval, "status": sub.status,
                                                "current_period_end": sub.current_period_end.isoformat() if sub.current_period_end else None,
                                                "cancel_at_period_end": sub.cancel_at_period_end},
        "transactions": [{"id": r.id, "date": r.occurred_on, "type": r.kind, "amount": _pounds(r.amount_pence), "currency": r.currency,
                          "category": r.category, "description": r.description, "source": r.provenance,
                          "corrects": r.corrects_id, "replaced_by_a_later_correction": r.id in superseded,
                          "recorded_at": r.created_at.isoformat()} for r in rows],
        "invoices": [{"id": i.id, "number": i.number, "client": i.client_name, "status": i.status, "total": _pounds(i.total_pence),
                      "currency": i.currency, "created_at": i.created_at.isoformat(), "updated_at": i.updated_at.isoformat(),
                      "data": i.data} for i in invoices],
    }
    name = f"doodoc-data-{datetime.now(UTC).date().isoformat()}.json"
    security_log.event("data_export", logging.INFO, kind="json")
    _notify(p.email, "A copy of your DooDoc data was downloaded", "A copy of your DooDoc data was downloaded")
    return JSONResponse(body, headers={"Content-Disposition": f'attachment; filename="{name}"'})


@router.get("/export/transactions.csv")
def export_transactions_csv(request: Request, p: Principal = Depends(current_principal), db: Session = Depends(get_session)):
    """Your current income and spending as a spreadsheet (corrections applied, superseded rows left out)."""
    limiter.check(p.tenant_id)
    _member(p)
    _recent(request, db, "export")
    rows = db.scalars(select(Transaction).where(Transaction.tenant_id == p.tenant_id).order_by(Transaction.occurred_on, Transaction.created_at)).all()
    gone = {r.corrects_id for r in rows if r.corrects_id}
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["Date", "Type", "Amount (GBP)", "Category", "Description", "Source"])
    label = {"income": "Money in", "expense": "Money out", "transfer": "Transfer (not counted)"}
    for r in rows:
        if r.id not in gone:
            w.writerow([r.occurred_on, label.get(r.kind, r.kind), _pounds(r.amount_pence), _safe_cell(r.category), _safe_cell(r.description),
                        "Bank import" if r.provenance == "bank_import" else "Entered by you"])
    name = f"doodoc-income-and-spending-{datetime.now(UTC).date().isoformat()}.csv"
    security_log.event("data_export", logging.INFO, kind="csv")
    _notify(p.email, "A copy of your DooDoc data was downloaded", "A copy of your income and spending was downloaded")
    return Response("\ufeff" + out.getvalue(), media_type="text/csv; charset=utf-8", headers={"Content-Disposition": f'attachment; filename="{name}"'})


def _erase_content(db: Session, tenant_id: str) -> dict:
    """Delete everything the member entered. Returns how many of each, for the confirmation message."""
    def count(model) -> int:
        return db.scalar(select(func.count()).select_from(model).where(model.tenant_id == tenant_id)) or 0
    counts = {"transactions": count(Transaction), "invoices": count(Invoice), "documents": count(Document)}
    # Children before parents. Document files in blob storage are deleted here too once documents can be uploaded.
    for model in (EvidenceLink, ExtractedField, Document, Transaction, Invoice, TaxCalculation):
        db.execute(delete(model).where(model.tenant_id == tenant_id))
    db.execute(delete(AuditEvent).where(AuditEvent.tenant_id == tenant_id, AuditEvent.entity.in_(("transaction", "invoice", "document"))))
    return counts


@router.post("/erase")
def erase_data(body: Confirm, request: Request, p: Principal = Depends(current_principal), db: Session = Depends(get_session)):
    """Delete all income, spending, saved invoices and documents. The account and membership stay."""
    limiter.check(p.tenant_id)
    _member(p)
    _recent(request, db, "erase")
    _confirmed(body)
    counts = _erase_content(db, p.tenant_id)
    db.add(AuditEvent(tenant_id=p.tenant_id, actor=p.actor, action="erase_data", entity="workspace", entity_id=p.tenant_id, detail=counts))
    log.info("member erased their data")
    security_log.event("data_erase", logging.INFO)
    _notify(p.email, "Your DooDoc data was erased", "Your income, spending and saved invoices were erased from DooDoc")
    return {"erased": counts}


@router.post("/delete")
def delete_account(body: Confirm, request: Request, p: Principal = Depends(current_principal), db: Session = Depends(get_session)):
    limiter.check(p.tenant_id)
    user_id = _member(p)
    _recent(request, db, "delete")
    _confirmed(body)
    sub = db.get(Subscription, p.tenant_id)
    if sub is not None and sub.status not in ENDED:
        gw = membership.get_gateway()
        if gw is None:
            raise HTTPException(503, "We cannot reach our payment provider right now, so nothing was deleted. Please try again shortly.")
        try:
            gw.cancel_subscription(sub.stripe_subscription_id)
        except Exception as e:
            log.error("account deletion stopped: could not cancel the membership with Stripe (%s)", type(e).__name__)
            raise HTTPException(502, "We could not cancel your membership with our payment provider, so nothing was deleted. "
                                     "Please try again, or contact us.") from None
    counts = _erase_content(db, p.tenant_id)
    db.execute(delete(AuditEvent).where(AuditEvent.tenant_id == p.tenant_id))
    db.execute(delete(UserSession).where(UserSession.user_id == user_id))
    db.execute(delete(Membership).where(or_(Membership.user_id == user_id, Membership.tenant_id == p.tenant_id)))
    db.execute(delete(User).where(User.id == user_id))
    keep = sub is not None or db.scalar(select(func.count()).select_from(BillingCustomer).where(BillingCustomer.tenant_id == p.tenant_id))
    if keep:   # payment and consent records must be kept for 6 years; they hang on this row
        db.execute(update(Tenant).where(Tenant.id == p.tenant_id).values(name="Deleted workspace"))
        db.add(AuditEvent(tenant_id=p.tenant_id, actor="deleted-member", action="delete_account", entity="workspace", entity_id=p.tenant_id))
    else:
        db.execute(delete(Tenant).where(Tenant.id == p.tenant_id))
    log.info("member deleted their account")
    security_log.event("account_deleted", logging.INFO)
    _notify(p.email, "Your DooDoc account was deleted", "Your DooDoc account was deleted")
    resp = JSONResponse({"deleted": True, "erased": counts, "billing_records_kept": bool(keep)})
    sessions.clear_cookie(resp)
    return resp
