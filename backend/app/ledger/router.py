"""Financial ledger, dashboard, cash flow, budgets, debts/assets & invoices."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field

from ..auth import AuthenticatedUser, current_user
from ..db import log_audit, member_transaction
from ..tax_engine import PersonalTaxInput, calculate_personal_tax, gbp_to_pence, pence_to_gbp

router = APIRouter(tags=["ledger-money"])

NON_TRADING_KINDS = {"transfer", "loan", "savings_transfer", "tax_payment", "personal"}


class TransactionInput(BaseModel):
    document_id: UUID | None = None
    organisation_id: UUID | None = None
    account_id: UUID | None = None
    type: Literal["income", "expense"]
    entry_kind: Literal[
        "trading", "employment", "property", "dividend", "interest",
        "transfer", "loan", "savings_transfer", "tax_payment", "personal"
    ] = "trading"
    transaction_date: date
    description: str = Field(min_length=1, max_length=200)
    amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    vat: Decimal = Field(default=Decimal("0"), ge=0, max_digits=14, decimal_places=2)
    category: str = Field(min_length=1, max_length=100)
    status: Literal["confirmed", "review"] = "confirmed"
    source_id: str | None = Field(default=None, max_length=200)
    is_recurring: bool = False
    recurrence_rule: str = Field(default="", max_length=50)


class InvoiceInput(BaseModel):
    number: str = Field(min_length=1, max_length=100)
    from_name: str = Field(default="", max_length=200)
    client: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=5000)
    amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    issue_date: date
    due_date: date
    status: Literal["paid", "unpaid"] = "unpaid"


class AccountInput(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    account_type: Literal["personal_bank", "business_bank", "cash", "savings", "credit_card", "loan"]
    opening_balance_gbp: Decimal = Field(default=Decimal("0"), max_digits=14, decimal_places=2)
    is_business: bool = False


class BudgetInput(BaseModel):
    category: str = Field(min_length=1, max_length=100)
    period: Literal["monthly", "quarterly", "annual"] = "monthly"
    limit_gbp: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    organisation_id: UUID | None = None


class DebtAssetInput(BaseModel):
    kind: Literal["asset", "debt"]
    name: str = Field(min_length=1, max_length=150)
    category: str = Field(default="General", max_length=100)
    balance_gbp: Decimal = Field(ge=0, max_digits=14, decimal_places=2)
    interest_rate: Decimal = Field(default=Decimal("0"), ge=0, le=100, max_digits=5, decimal_places=2)
    monthly_repayment_gbp: Decimal = Field(default=Decimal("0"), ge=0, max_digits=14, decimal_places=2)


def _net_pence(row: dict[str, Any], vat_registered: bool) -> int:
    gross = gbp_to_pence(row["amount"])
    vat = gbp_to_pence(row.get("vat") or 0) if vat_registered else 0
    return max(0, gross - vat)


def _invalidate_calculations(conn, owner_id: UUID, reason: str) -> None:
    conn.execute(
        """UPDATE doodoc.tax_calculations
           SET verification_status = 'stale', invalidated_reason = %s
           WHERE owner_id = %s AND verification_status <> 'stale'""",
        (reason, owner_id),
    )


def compute_financial_summary(conn, member: dict[str, Any], organisation_id: UUID | None = None) -> dict[str, Any]:
    owner_id = member["id"]
    vat_reg = bool(member.get("vat_registered"))
    org_filter = "AND organisation_id = %s" if organisation_id else "AND organisation_id IS NULL"
    params: tuple[Any, ...] = (owner_id, organisation_id) if organisation_id else (owner_id,)

    tx_rows = conn.execute(
        f"""SELECT id, type, entry_kind, transaction_date, description, amount, vat, category, status, is_recurring
            FROM doodoc.transactions
            WHERE owner_id = %s {org_filter}
            ORDER BY transaction_date DESC, created_at DESC""",
        params,
    ).fetchall()

    today_dt = date.today()
    month_start = today_dt.replace(day=1)
    # 6-month series
    monthly_map: dict[str, dict[str, int]] = {}
    for offset in range(5, -1, -1):
        m = (today_dt.replace(day=1) - timedelta(days=offset * 28)).replace(day=1)
        key = m.strftime("%Y-%m")
        monthly_map[key] = {"income_pence": 0, "expenses_pence": 0}

    month_income_p = 0
    month_expense_p = 0
    ytd_trading_rev_p = 0
    ytd_trading_exp_p = 0
    tax_year_start = date(today_dt.year if (today_dt.month, today_dt.day) >= (4, 6) else today_dt.year - 1, 4, 6)

    for r in tx_rows:
        kind = r.get("entry_kind") or "trading"
        tx_date = r["transaction_date"]
        net_p = _net_pence(r, vat_reg)
        mkey = tx_date.strftime("%Y-%m")
        if kind not in NON_TRADING_KINDS:
            if mkey in monthly_map:
                if r["type"] == "income":
                    monthly_map[mkey]["income_pence"] += net_p
                else:
                    monthly_map[mkey]["expenses_pence"] += net_p
            if tx_date >= month_start:
                if r["type"] == "income":
                    month_income_p += net_p
                else:
                    month_expense_p += net_p
            if tx_date >= tax_year_start and kind == "trading":
                if r["type"] == "income":
                    ytd_trading_rev_p += net_p
                else:
                    ytd_trading_exp_p += net_p

    goals = conn.execute(
        "SELECT id, name, goal_type, target_pence, current_pence, monthly_allocation_pence FROM doodoc.savings_goals WHERE owner_id = %s",
        (owner_id,),
    ).fetchall()
    planned_savings_p = sum(int(g["monthly_allocation_pence"]) for g in goals if g["goal_type"] != "tax_reserve")
    tax_reserve_current_p = sum(int(g["current_pence"]) for g in goals if g["goal_type"] == "tax_reserve")
    planned_tax_alloc_p = sum(int(g["monthly_allocation_pence"]) for g in goals if g["goal_type"] == "tax_reserve")

    tax_est = calculate_personal_tax(
        PersonalTaxInput(
            tax_year="2026-27",
            jurisdiction=member.get("jurisdiction") or "england_wales_ni",
            trading_revenue_pence=ytd_trading_rev_p,
            trading_expenses_pence=ytd_trading_exp_p,
            tax_reserve_pence=tax_reserve_current_p,
        )
    )
    if planned_tax_alloc_p == 0:
        planned_tax_alloc_p = tax_est["totals"]["monthly_allocation_pence"]

    remaining_cash_p = month_income_p - month_expense_p - planned_savings_p - planned_tax_alloc_p

    series = []
    for key in sorted(monthly_map.keys()):
        dt = date.fromisoformat(f"{key}-01")
        series.append({
            "month": dt.strftime("%b"),
            "month_key": key,
            "income_gbp": float(pence_to_gbp(monthly_map[key]["income_pence"])),
            "expenses_gbp": float(pence_to_gbp(monthly_map[key]["expenses_pence"])),
        })

    return {
        "currency": "GBP",
        "month": {
            "income_gbp": str(pence_to_gbp(month_income_p)),
            "expenses_gbp": str(pence_to_gbp(month_expense_p)),
            "planned_savings_gbp": str(pence_to_gbp(planned_savings_p)),
            "planned_tax_reserve_gbp": str(pence_to_gbp(planned_tax_alloc_p)),
            "remaining_cash_gbp": str(pence_to_gbp(remaining_cash_p)),
        },
        "cashflow_series": series,
        "tax_reserve": {
            "estimated_annual_tax_gbp": tax_est["totals"]["total_tax_gbp"],
            "current_reserve_gbp": str(pence_to_gbp(tax_reserve_current_p)),
            "shortfall_gbp": tax_est["totals"]["reserve_shortfall_gbp"],
            "monthly_allocation_gbp": tax_est["totals"]["monthly_allocation_gbp"],
            "coverage_pct": (
                min(100, round((tax_reserve_current_p / tax_est["totals"]["total_tax_pence"]) * 100))
                if tax_est["totals"]["total_tax_pence"] > 0
                else 100
            ),
        },
        "goals": [
            {
                "id": str(g["id"]),
                "name": g["name"],
                "goal_type": g["goal_type"],
                "target_gbp": str(pence_to_gbp(g["target_pence"])),
                "current_gbp": str(pence_to_gbp(g["current_pence"])),
                "monthly_allocation_gbp": str(pence_to_gbp(g["monthly_allocation_pence"])),
            }
            for g in goals
        ],
        "separation_note": "Transfers, loan proceeds and savings allocations are separated from taxable trading profit.",
    }


@router.get("/v1/dashboard")
def get_dashboard(
    organisation_id: UUID | None = None,
    user: AuthenticatedUser = Depends(current_user),
) -> dict[str, Any]:
    with member_transaction(user.subject) as (conn, member):
        summary = compute_financial_summary(conn, member, organisation_id)
        recent_tx = conn.execute(
            """SELECT id, document_id, type, entry_kind, transaction_date, description, amount, vat, category, status, created_at
               FROM doodoc.transactions WHERE owner_id = %s ORDER BY transaction_date DESC, created_at DESC LIMIT 5""",
            (member["id"],),
        ).fetchall()
        recent_docs = conn.execute(
            """SELECT id, name, doc_class, review_status, created_at
               FROM doodoc.documents WHERE owner_id = %s ORDER BY created_at DESC LIMIT 5""",
            (member["id"],),
        ).fetchall()
        notifications = conn.execute(
            "SELECT id, kind, title, body, action_url, created_at FROM doodoc.notifications WHERE owner_id = %s AND read_at IS NULL ORDER BY created_at DESC LIMIT 5",
            (member["id"],),
        ).fetchall()
        return {
            **summary,
            "recent_transactions": [dict(r) for r in recent_tx],
            "recent_documents": [dict(r) for r in recent_docs],
            "notifications": [dict(n) for n in notifications],
        }


@router.get("/v1/financial/summary")
def financial_summary(
    organisation_id: UUID | None = None,
    user: AuthenticatedUser = Depends(current_user),
) -> dict[str, Any]:
    with member_transaction(user.subject) as (conn, member):
        return compute_financial_summary(conn, member, organisation_id)


@router.get("/v1/cashflow/forecast")
def cashflow_forecast(
    months: int = Query(6, ge=1, le=24),
    organisation_id: UUID | None = None,
    user: AuthenticatedUser = Depends(current_user),
) -> dict[str, Any]:
    with member_transaction(user.subject) as (conn, member):
        accounts = conn.execute(
            "SELECT current_balance_pence FROM doodoc.financial_accounts WHERE owner_id = %s",
            (member["id"],),
        ).fetchall()
        opening_p = sum(int(a["current_balance_pence"]) for a in accounts)
        summary = compute_financial_summary(conn, member, organisation_id)
        avg_in_p = gbp_to_pence(summary["month"]["income_gbp"])
        avg_out_p = gbp_to_pence(summary["month"]["expenses_gbp"])
        tax_alloc_p = gbp_to_pence(summary["month"]["planned_tax_reserve_gbp"])
        save_alloc_p = gbp_to_pence(summary["month"]["planned_savings_gbp"])

        running_p = opening_p
        forecast = []
        today_dt = date.today().replace(day=1)
        for i in range(months):
            dt = (today_dt + timedelta(days=32 * i)).replace(day=1)
            net_p = avg_in_p - avg_out_p - tax_alloc_p - save_alloc_p
            running_p += net_p
            forecast.append({
                "month": dt.strftime("%b %Y"),
                "projected_inflow_gbp": str(pence_to_gbp(avg_in_p)),
                "projected_outflow_gbp": str(pence_to_gbp(avg_out_p)),
                "tax_and_savings_alloc_gbp": str(pence_to_gbp(tax_alloc_p + save_alloc_p)),
                "projected_closing_balance_gbp": str(pence_to_gbp(running_p)),
            })
        return {
            "opening_balance_gbp": str(pence_to_gbp(opening_p)),
            "horizon_months": months,
            "forecast": forecast,
            "note": "Forecast uses current monthly run-rate and separates tax/savings allocations from bank balances.",
        }


@router.get("/v1/accounts")
def list_accounts(user: AuthenticatedUser = Depends(current_user)) -> list[dict[str, Any]]:
    with member_transaction(user.subject) as (conn, member):
        rows = conn.execute(
            "SELECT * FROM doodoc.financial_accounts WHERE owner_id = %s ORDER BY created_at DESC",
            (member["id"],),
        ).fetchall()
        return [
            {
                **dict(r),
                "opening_balance_gbp": str(pence_to_gbp(r["opening_balance_pence"])),
                "current_balance_gbp": str(pence_to_gbp(r["current_balance_pence"])),
            }
            for r in rows
        ]


@router.post("/v1/accounts", status_code=status.HTTP_201_CREATED)
def create_account(payload: AccountInput, user: AuthenticatedUser = Depends(current_user)) -> dict[str, Any]:
    with member_transaction(user.subject) as (conn, member):
        bal_p = gbp_to_pence(payload.opening_balance_gbp)
        row = conn.execute(
            """INSERT INTO doodoc.financial_accounts
               (id, owner_id, name, account_type, opening_balance_pence, current_balance_pence, is_business)
               VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING *""",
            (uuid4(), member["id"], payload.name.strip(), payload.account_type, bal_p, bal_p, payload.is_business),
        ).fetchone()
        return {**dict(row), "current_balance_gbp": str(pence_to_gbp(row["current_balance_pence"]))}


@router.get("/v1/budgets")
def list_budgets(user: AuthenticatedUser = Depends(current_user)) -> list[dict[str, Any]]:
    with member_transaction(user.subject) as (conn, member):
        budgets = conn.execute(
            "SELECT * FROM doodoc.budgets WHERE owner_id = %s ORDER BY category",
            (member["id"],),
        ).fetchall()
        month_start = date.today().replace(day=1)
        tx_spend = conn.execute(
            """SELECT category, COALESCE(SUM(amount), 0) AS spent
               FROM doodoc.transactions
               WHERE owner_id = %s AND type = 'expense' AND transaction_date >= %s
               GROUP BY category""",
            (member["id"], month_start),
        ).fetchall()
        spent_map = {r["category"]: gbp_to_pence(r["spent"]) for r in tx_spend}
        return [
            {
                "id": str(b["id"]),
                "category": b["category"],
                "period": b["period"],
                "limit_gbp": str(pence_to_gbp(b["limit_pence"])),
                "spent_gbp": str(pence_to_gbp(spent_map.get(b["category"], 0))),
                "utilisation_pct": min(100, round((spent_map.get(b["category"], 0) / b["limit_pence"]) * 100)) if b["limit_pence"] > 0 else 0,
            }
            for b in budgets
        ]


@router.post("/v1/budgets", status_code=status.HTTP_201_CREATED)
def upsert_budget(payload: BudgetInput, user: AuthenticatedUser = Depends(current_user)) -> dict[str, Any]:
    with member_transaction(user.subject) as (conn, member):
        limit_p = gbp_to_pence(payload.limit_gbp)
        row = conn.execute(
            """INSERT INTO doodoc.budgets (id, owner_id, organisation_id, category, period, limit_pence)
               VALUES (%s, %s, %s, %s, %s, %s)
               ON CONFLICT (owner_id, category, period) DO UPDATE SET limit_pence = EXCLUDED.limit_pence, updated_at = now()
               RETURNING *""",
            (uuid4(), member["id"], payload.organisation_id, payload.category.strip(), payload.period, limit_p),
        ).fetchone()
        return {"id": str(row["id"]), "category": row["category"], "period": row["period"], "limit_gbp": str(pence_to_gbp(row["limit_pence"]))}


@router.delete("/v1/budgets/{budget_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_budget(budget_id: UUID, user: AuthenticatedUser = Depends(current_user)) -> None:
    with member_transaction(user.subject) as (conn, member):
        conn.execute("DELETE FROM doodoc.budgets WHERE id = %s AND owner_id = %s", (budget_id, member["id"]))


@router.get("/v1/debts-assets")
def list_debts_assets(user: AuthenticatedUser = Depends(current_user)) -> dict[str, Any]:
    with member_transaction(user.subject) as (conn, member):
        rows = conn.execute(
            "SELECT * FROM doodoc.debts_and_assets WHERE owner_id = %s ORDER BY kind, name",
            (member["id"],),
        ).fetchall()
        assets_p = sum(int(r["balance_pence"]) for r in rows if r["kind"] == "asset")
        debts_p = sum(int(r["balance_pence"]) for r in rows if r["kind"] == "debt")
        return {
            "items": [
                {
                    "id": str(r["id"]),
                    "kind": r["kind"],
                    "name": r["name"],
                    "category": r["category"],
                    "balance_gbp": str(pence_to_gbp(r["balance_pence"])),
                    "interest_rate": str(r["interest_rate"]),
                    "monthly_repayment_gbp": str(pence_to_gbp(r["monthly_repayment_pence"])),
                }
                for r in rows
            ],
            "total_assets_gbp": str(pence_to_gbp(assets_p)),
            "total_debts_gbp": str(pence_to_gbp(debts_p)),
            "net_worth_gbp": str(pence_to_gbp(assets_p - debts_p)),
        }


@router.post("/v1/debts-assets", status_code=status.HTTP_201_CREATED)
def add_debt_asset(payload: DebtAssetInput, user: AuthenticatedUser = Depends(current_user)) -> dict[str, Any]:
    with member_transaction(user.subject) as (conn, member):
        row = conn.execute(
            """INSERT INTO doodoc.debts_and_assets (id, owner_id, kind, name, category, balance_pence, interest_rate, monthly_repayment_pence)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s) RETURNING *""",
            (
                uuid4(), member["id"], payload.kind, payload.name.strip(), payload.category.strip(),
                gbp_to_pence(payload.balance_gbp), payload.interest_rate, gbp_to_pence(payload.monthly_repayment_gbp),
            ),
        ).fetchone()
        return {"id": str(row["id"]), "kind": row["kind"], "name": row["name"], "balance_gbp": str(pence_to_gbp(row["balance_pence"]))}


@router.delete("/v1/debts-assets/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_debt_asset(item_id: UUID, user: AuthenticatedUser = Depends(current_user)) -> None:
    with member_transaction(user.subject) as (conn, member):
        conn.execute("DELETE FROM doodoc.debts_and_assets WHERE id = %s AND owner_id = %s", (item_id, member["id"]))


@router.get("/v1/transactions")
def list_transactions(
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    user: AuthenticatedUser = Depends(current_user),
) -> list[dict[str, Any]]:
    with member_transaction(user.subject) as (conn, member):
        rows = conn.execute(
            """SELECT id, owner_id, organisation_id, account_id, document_id, type, entry_kind,
                      transaction_date, description, amount, vat, category, status, is_recurring, created_at, updated_at
               FROM doodoc.transactions WHERE owner_id = %s
               ORDER BY transaction_date DESC, created_at DESC LIMIT %s OFFSET %s""",
            (member["id"], limit, offset),
        ).fetchall()
        return [dict(r) for r in rows]


@router.post("/v1/transactions", status_code=status.HTTP_201_CREATED)
def create_transaction(payload: TransactionInput, user: AuthenticatedUser = Depends(current_user)) -> dict[str, Any]:
    with member_transaction(user.subject) as (conn, member):
        if payload.vat > payload.amount:
            raise HTTPException(status_code=422, detail="vat must not exceed amount")
        tx_id = uuid4()
        row = conn.execute(
            """INSERT INTO doodoc.transactions
               (id, owner_id, organisation_id, account_id, document_id, type, entry_kind, transaction_date,
                description, amount, vat, category, status, source_id, is_recurring, recurrence_rule)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
               RETURNING *""",
            (
                tx_id, member["id"], payload.organisation_id, payload.account_id, payload.document_id,
                payload.type, payload.entry_kind, payload.transaction_date, payload.description.strip(),
                payload.amount, payload.vat, payload.category.strip(), payload.status, payload.source_id,
                payload.is_recurring, payload.recurrence_rule,
            ),
        ).fetchone()
        conn.execute(
            """INSERT INTO doodoc.ledger_entries
               (id, owner_id, organisation_id, transaction_id, account_id, entry_date, direction, amount_pence, entry_kind)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)""",
            (
                uuid4(), member["id"], payload.organisation_id, tx_id, payload.account_id,
                payload.transaction_date, "credit" if payload.type == "income" else "debit",
                gbp_to_pence(payload.amount), payload.entry_kind,
            ),
        )
        _invalidate_calculations(conn, member["id"], "Transaction added")
        return dict(row)


@router.put("/v1/transactions/{record_id}")
def update_transaction(record_id: UUID, payload: TransactionInput, user: AuthenticatedUser = Depends(current_user)) -> dict[str, Any]:
    with member_transaction(user.subject) as (conn, member):
        if payload.vat > payload.amount:
            raise HTTPException(status_code=422, detail="vat must not exceed amount")
        row = conn.execute(
            """UPDATE doodoc.transactions
               SET document_id = %s, organisation_id = %s, account_id = %s, type = %s, entry_kind = %s,
                   transaction_date = %s, description = %s, amount = %s, vat = %s, category = %s, status = %s
               WHERE id = %s AND owner_id = %s
               RETURNING *""",
            (
                payload.document_id, payload.organisation_id, payload.account_id, payload.type, payload.entry_kind,
                payload.transaction_date, payload.description.strip(), payload.amount, payload.vat,
                payload.category.strip(), payload.status, record_id, member["id"],
            ),
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Transaction not found")
        _invalidate_calculations(conn, member["id"], "Transaction updated")
        return dict(row)


@router.delete("/v1/transactions/{record_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_transaction(record_id: UUID, user: AuthenticatedUser = Depends(current_user)) -> None:
    with member_transaction(user.subject) as (conn, member):
        row = conn.execute(
            "DELETE FROM doodoc.transactions WHERE id = %s AND owner_id = %s RETURNING id",
            (record_id, member["id"]),
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Transaction not found")
        _invalidate_calculations(conn, member["id"], "Transaction deleted")


@router.get("/v1/invoices")
def list_invoices(
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    user: AuthenticatedUser = Depends(current_user),
) -> list[dict[str, Any]]:
    with member_transaction(user.subject) as (conn, member):
        rows = conn.execute(
            "SELECT * FROM doodoc.invoices WHERE owner_id = %s ORDER BY created_at DESC, id LIMIT %s OFFSET %s",
            (member["id"], limit, offset),
        ).fetchall()
        return [dict(r) for r in rows]


@router.post("/v1/invoices", status_code=status.HTTP_201_CREATED)
def create_invoice(payload: InvoiceInput, user: AuthenticatedUser = Depends(current_user)) -> dict[str, Any]:
    if payload.due_date < payload.issue_date:
        raise HTTPException(status_code=422, detail="due_date must not precede issue_date")
    with member_transaction(user.subject) as (conn, member):
        row = conn.execute(
            """INSERT INTO doodoc.invoices (id, owner_id, number, from_name, client, description, amount, issue_date, due_date, status)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING *""",
            (uuid4(), member["id"], payload.number, payload.from_name, payload.client, payload.description,
             payload.amount, payload.issue_date, payload.due_date, payload.status),
        ).fetchone()
        return dict(row)


@router.put("/v1/invoices/{record_id}")
def update_invoice(record_id: UUID, payload: InvoiceInput, user: AuthenticatedUser = Depends(current_user)) -> dict[str, Any]:
    if payload.due_date < payload.issue_date:
        raise HTTPException(status_code=422, detail="due_date must not precede issue_date")
    with member_transaction(user.subject) as (conn, member):
        row = conn.execute(
            """UPDATE doodoc.invoices
               SET number = %s, from_name = %s, client = %s, description = %s,
                   amount = %s, issue_date = %s, due_date = %s, status = %s
               WHERE id = %s AND owner_id = %s RETURNING *""",
            (payload.number, payload.from_name, payload.client, payload.description,
             payload.amount, payload.issue_date, payload.due_date, payload.status, record_id, member["id"]),
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Invoice not found")
        return dict(row)


@router.delete("/v1/invoices/{record_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_invoice(record_id: UUID, user: AuthenticatedUser = Depends(current_user)) -> None:
    with member_transaction(user.subject) as (conn, member):
        row = conn.execute("DELETE FROM doodoc.invoices WHERE id = %s AND owner_id = %s RETURNING id", (record_id, member["id"])).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Invoice not found")
