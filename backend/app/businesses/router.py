"""Business workspaces, reports & public enquiries."""

from __future__ import annotations

from datetime import date
from typing import Any, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field

from ..auth import AuthenticatedUser, current_user
from ..db import member_transaction, raw_transaction
from ..tax_engine import PersonalTaxInput, calculate_personal_tax, gbp_to_pence, pence_to_gbp

router = APIRouter(tags=["business-reports-enquiries"])


class BusinessWorkspaceInput(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    entity_type: Literal["sole_trader", "landlord", "limited_company", "partnership", "accountant_practice"] = "sole_trader"
    company_number: str = Field(default="", max_length=40)
    vat_number: str = Field(default="", max_length=40)
    vat_registered: bool = False
    accounting_period_start: date | None = None
    accounting_period_end: date | None = None


class EnquiryInput(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    email: str = Field(min_length=3, max_length=320)
    message: str = Field(min_length=1, max_length=5000)


@router.get("/v1/businesses")
def list_businesses(user: AuthenticatedUser = Depends(current_user)) -> list[dict[str, Any]]:
    with member_transaction(user.subject) as (conn, member):
        rows = conn.execute(
            "SELECT * FROM doodoc.organisations WHERE owner_id = %s ORDER BY created_at DESC",
            (member["id"],),
        ).fetchall()
        return [dict(r) for r in rows]


@router.post("/v1/businesses", status_code=status.HTTP_201_CREATED)
def create_business(payload: BusinessWorkspaceInput, user: AuthenticatedUser = Depends(current_user)) -> dict[str, Any]:
    with member_transaction(user.subject) as (conn, member):
        org_id = uuid4()
        row = conn.execute(
            """INSERT INTO doodoc.organisations
               (id, owner_id, name, entity_type, company_number, vat_number, vat_registered,
                accounting_period_start, accounting_period_end)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING *""",
            (
                org_id, member["id"], payload.name.strip(), payload.entity_type,
                payload.company_number.strip(), payload.vat_number.strip(), payload.vat_registered,
                payload.accounting_period_start, payload.accounting_period_end,
            ),
        ).fetchone()
        conn.execute(
            "INSERT INTO doodoc.memberships (id, organisation_id, member_id, role) VALUES (%s, %s, %s, 'owner')",
            (uuid4(), org_id, member["id"]),
        )
        return dict(row)


@router.get("/v1/reports")
def generate_report(
    report_type: Literal["pnl", "tax_summary", "evidence_audit", "mtd_summary"] = Query("pnl"),
    from_date: date = Query(default=date(2026, 4, 6)),
    to_date: date = Query(default=date(2027, 4, 5)),
    organisation_id: UUID | None = None,
    user: AuthenticatedUser = Depends(current_user),
) -> dict[str, Any]:
    if to_date < from_date:
        raise HTTPException(status_code=422, detail="to_date must not precede from_date")
    with member_transaction(user.subject) as (conn, member):
        org_sql = "AND organisation_id = %s" if organisation_id else "AND organisation_id IS NULL"
        params: tuple[Any, ...] = (member["id"], from_date, to_date, organisation_id) if organisation_id else (member["id"], from_date, to_date)
        rows = conn.execute(
            f"""SELECT id, type, entry_kind, transaction_date, description, amount, vat, category, status, document_id
                FROM doodoc.transactions
                WHERE owner_id = %s AND transaction_date BETWEEN %s AND %s {org_sql}
                ORDER BY transaction_date DESC""",
            params,
        ).fetchall()
        vat_reg = bool(member.get("vat_registered"))
        income_p = 0
        expense_p = 0
        by_category: dict[str, int] = {}
        evidence_backed = 0
        for r in rows:
            if r["entry_kind"] in {"transfer", "loan", "savings_transfer", "tax_payment", "personal"}:
                continue
            net_p = max(0, gbp_to_pence(r["amount"]) - (gbp_to_pence(r["vat"] or 0) if vat_reg else 0))
            if r["type"] == "income":
                income_p += net_p
            else:
                expense_p += net_p
                by_category[r["category"]] = by_category.get(r["category"], 0) + net_p
            if r["document_id"]:
                evidence_backed += 1

        tax_est = calculate_personal_tax(
            PersonalTaxInput(
                jurisdiction=member.get("jurisdiction") or "england_wales_ni",
                trading_revenue_pence=income_p,
                trading_expenses_pence=expense_p,
            )
        )
        return {
            "report_type": report_type,
            "period": {"from": str(from_date), "to": str(to_date)},
            "income_gbp": str(pence_to_gbp(income_p)),
            "expenses_gbp": str(pence_to_gbp(expense_p)),
            "net_profit_gbp": str(pence_to_gbp(income_p - expense_p)),
            "expense_breakdown": [
                {"category": k, "amount_gbp": str(pence_to_gbp(v))} for k, v in sorted(by_category.items())
            ],
            "tax_estimate": tax_est["totals"],
            "transaction_count": len(rows),
            "evidence_backed_count": evidence_backed,
            "evidence_coverage_pct": round((evidence_backed / len(rows)) * 100) if rows else 100,
        }


@router.post("/v1/public/enquiries", status_code=status.HTTP_201_CREATED)
def create_enquiry(payload: EnquiryInput) -> dict[str, str]:
    with raw_transaction() as conn:
        row = conn.execute(
            "INSERT INTO doodoc.enquiries (id, name, email, message) VALUES (%s, %s, %s, %s) RETURNING id",
            (uuid4(), payload.name.strip(), payload.email.strip().lower(), payload.message.strip()),
        ).fetchone()
        return {"id": str(row["id"]), "status": "received"}
