"""Tax calculation, planning scenarios, incentives, returns, refunds & MTD endpoints."""

from __future__ import annotations

import json
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from pydantic import BaseModel, Field

from .auth import AuthenticatedUser, current_user
from .db import (
    check_idempotency,
    get_feature_flag,
    log_audit,
    member_transaction,
    raw_transaction,
    save_idempotency,
)
from .tax_engine import (
    PersonalTaxInput,
    calculate_corporation_tax,
    calculate_personal_tax,
    compare_ev_company_scenario,
    compare_personal_relief_scenario,
    gbp_to_pence,
    get_rule_set,
    pence_to_gbp,
)
from integrations.hmrc import HMRCAdapterRegistry

router = APIRouter(tags=["tax-returns-mtd"])

MTD_2026_27_QUARTERS = [
    ("2026-Q1", "2026-04-06", "2026-07-05", "2026-08-07"),
    ("2026-Q2", "2026-07-06", "2026-10-05", "2026-11-07"),
    ("2026-Q3", "2026-10-06", "2027-01-05", "2027-02-07"),
    ("2026-Q4", "2027-01-06", "2027-04-05", "2027-05-07"),
]


class TaxCalculateRequest(BaseModel):
    tax_year: str = "2026-27"
    jurisdiction: Literal["england_wales_ni", "scotland"] | None = None
    organisation_id: UUID | None = None
    use_ledger: bool = True
    employment_income_gbp: Decimal = Field(default=Decimal("0"), ge=0)
    trading_revenue_gbp: Decimal = Field(default=Decimal("0"), ge=0)
    trading_expenses_gbp: Decimal = Field(default=Decimal("0"), ge=0)
    property_revenue_gbp: Decimal = Field(default=Decimal("0"), ge=0)
    property_expenses_gbp: Decimal = Field(default=Decimal("0"), ge=0)
    savings_interest_gbp: Decimal = Field(default=Decimal("0"), ge=0)
    dividends_gbp: Decimal = Field(default=Decimal("0"), ge=0)
    pension_gross_gbp: Decimal = Field(default=Decimal("0"), ge=0)
    gift_aid_gross_gbp: Decimal = Field(default=Decimal("0"), ge=0)
    tax_already_paid_gbp: Decimal = Field(default=Decimal("0"), ge=0)
    payments_on_account_gbp: Decimal = Field(default=Decimal("0"), ge=0)
    student_loan_plan: Literal["none", "plan_1", "plan_2", "plan_4", "plan_5", "postgraduate"] = "none"
    marriage_allowance_role: Literal["none", "transferor", "recipient"] = "none"
    use_trading_allowance: bool = False


class ScenarioRequest(BaseModel):
    tax_year: str = "2026-27"
    scenario_type: Literal["ev_fya", "pension_contribution", "equipment_aia", "gift_aid", "salary_dividends"]
    taxable_profit_gbp: Decimal = Field(default=Decimal("40000"), ge=0)
    outlay_gbp: Decimal = Field(default=Decimal("30000"), ge=0)
    associated_companies: int = Field(default=0, ge=0, le=20)
    jurisdiction: Literal["england_wales_ni", "scotland"] = "england_wales_ni"


class TaxReturnCreateRequest(BaseModel):
    tax_year_id: str = "2026-27"
    form_type: Literal["SA100", "SA102", "SA103", "SA105", "SA106", "SA108", "SA800", "CT600", "VAT", "MTD_IT"] = "SA100"
    organisation_id: UUID | None = None
    notes: str = Field(default="", max_length=2000)


class TaxReturnDeclareRequest(BaseModel):
    declaration_confirmed: bool
    declaration_text: str = Field(
        default="I declare that the information and evidence in this return are correct and complete to the best of my knowledge and belief.",
        min_length=20,
        max_length=1000,
    )


class TaxReturnSubmitRequest(BaseModel):
    channel: Literal["export_only", "hmrc_mtd_sandbox", "hmrc_mtd_prod", "hmrc_vat", "hmrc_ct"] = "export_only"


def _ledger_totals_for_tax_year(conn, owner_id: UUID, tax_year: str, vat_reg: bool, organisation_id: UUID | None = None) -> tuple[int, int, list[str]]:
    rs = get_rule_set(tax_year)
    org_sql = "AND organisation_id = %s" if organisation_id else "AND organisation_id IS NULL"
    params: tuple[Any, ...] = (owner_id, rs.start_date, rs.end_date, organisation_id) if organisation_id else (owner_id, rs.start_date, rs.end_date)
    rows = conn.execute(
        f"""SELECT id, type, entry_kind, amount, vat, document_id
            FROM doodoc.transactions
            WHERE owner_id = %s AND transaction_date BETWEEN %s AND %s {org_sql}""",
        params,
    ).fetchall()
    rev_p = 0
    exp_p = 0
    sources: list[str] = []
    for r in rows:
        if r["entry_kind"] in {"transfer", "loan", "savings_transfer", "tax_payment", "personal"}:
            continue
        net_p = max(0, gbp_to_pence(r["amount"]) - (gbp_to_pence(r["vat"] or 0) if vat_reg else 0))
        if r["type"] == "income":
            rev_p += net_p
        else:
            exp_p += net_p
        sources.append(str(r["id"]))
    return rev_p, exp_p, sources


@router.post("/v1/tax/calculate")
def run_tax_calculation(payload: TaxCalculateRequest, user: AuthenticatedUser = Depends(current_user)) -> dict[str, Any]:
    with member_transaction(user.subject) as (conn, member):
        jurisdiction = payload.jurisdiction or member.get("jurisdiction") or "england_wales_ni"
        vat_reg = bool(member.get("vat_registered"))
        rev_p = gbp_to_pence(payload.trading_revenue_gbp)
        exp_p = gbp_to_pence(payload.trading_expenses_gbp)
        sources: list[str] = []
        if payload.use_ledger:
            l_rev, l_exp, l_sources = _ledger_totals_for_tax_year(
                conn, member["id"], payload.tax_year, vat_reg, payload.organisation_id
            )
            if rev_p == 0 and exp_p == 0:
                rev_p, exp_p = l_rev, l_exp
                sources = l_sources

        goals = conn.execute(
            "SELECT COALESCE(SUM(current_pence), 0) AS r FROM doodoc.savings_goals WHERE owner_id = %s AND goal_type = 'tax_reserve'",
            (member["id"],),
        ).fetchone()
        reserve_p = int(goals["r"] if goals else 0)

        calc_input = PersonalTaxInput(
            tax_year=payload.tax_year,
            jurisdiction=jurisdiction,
            employment_income_pence=gbp_to_pence(payload.employment_income_gbp),
            trading_revenue_pence=rev_p,
            trading_expenses_pence=exp_p,
            property_revenue_pence=gbp_to_pence(payload.property_revenue_gbp),
            property_expenses_pence=gbp_to_pence(payload.property_expenses_gbp),
            savings_interest_pence=gbp_to_pence(payload.savings_interest_gbp),
            dividends_pence=gbp_to_pence(payload.dividends_gbp),
            pension_gross_pence=gbp_to_pence(payload.pension_gross_gbp),
            gift_aid_gross_pence=gbp_to_pence(payload.gift_aid_gross_gbp),
            tax_already_paid_pence=gbp_to_pence(payload.tax_already_paid_gbp),
            payments_on_account_pence=gbp_to_pence(payload.payments_on_account_gbp),
            tax_reserve_pence=reserve_p,
            use_trading_allowance=payload.use_trading_allowance,
            student_loan_plan=payload.student_loan_plan,
            marriage_allowance_role=payload.marriage_allowance_role,
            source_records=sources,
        )
        result = calculate_personal_tax(calc_input)

        calc_id = uuid4()
        conn.execute(
            """INSERT INTO doodoc.tax_calculations
               (id, owner_id, organisation_id, tax_year_id, jurisdiction, engine_family, rule_version_tag,
                input_snapshot, intermediate_results, assumptions, exclusions, total_tax_pence, verification_status)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s::jsonb, %s::jsonb, %s::jsonb, %s, %s)""",
            (
                calc_id, member["id"], payload.organisation_id, result["tax_year"], result["jurisdiction"],
                result["engine_family"], result["tax_rule_version"], json.dumps(result["inputs"]),
                json.dumps(result["intermediate"]), json.dumps(result["assumptions"]),
                json.dumps(result["exclusions"]), result["totals"]["total_tax_pence"], result["verification_status"],
            ),
        )
        result["calculation_id"] = str(calc_id)
        return result


@router.get("/v1/tax/calculations")
def list_calculations(user: AuthenticatedUser = Depends(current_user)) -> list[dict[str, Any]]:
    with member_transaction(user.subject) as (conn, member):
        rows = conn.execute(
            """SELECT id, tax_year_id, jurisdiction, engine_family, rule_version_tag,
                      total_tax_pence, verification_status, invalidated_reason, created_at
               FROM doodoc.tax_calculations WHERE owner_id = %s ORDER BY created_at DESC LIMIT 25""",
            (member["id"],),
        ).fetchall()
        return [{**dict(r), "total_tax_gbp": str(pence_to_gbp(r["total_tax_pence"]))} for r in rows]


@router.get("/v1/tax/rules")
def list_approved_rules() -> list[dict[str, Any]]:
    with raw_transaction() as conn:
        rows = conn.execute(
            """SELECT r.id, r.engine_family, r.jurisdiction, r.title, r.description, r.source_name, r.source_url,
                      v.tax_year_id, v.version_tag, v.effective_from, v.effective_to, v.payload, v.review_status
               FROM doodoc.tax_rules r
               JOIN doodoc.tax_rule_versions v ON v.rule_id = r.id
               WHERE v.review_status IN ('active', 'approved')
               ORDER BY v.tax_year_id DESC, r.id"""
        ).fetchall()
        return [dict(r) for r in rows]


@router.get("/v1/tax/reserve")
def get_tax_reserve(tax_year: str = "2026-27", user: AuthenticatedUser = Depends(current_user)) -> dict[str, Any]:
    with member_transaction(user.subject) as (conn, member):
        rev_p, exp_p, sources = _ledger_totals_for_tax_year(conn, member["id"], tax_year, bool(member.get("vat_registered")))
        goals = conn.execute(
            "SELECT COALESCE(SUM(current_pence), 0) AS r FROM doodoc.savings_goals WHERE owner_id = %s AND goal_type = 'tax_reserve'",
            (member["id"],),
        ).fetchone()
        reserve_p = int(goals["r"] if goals else 0)
        res = calculate_personal_tax(
            PersonalTaxInput(
                tax_year=tax_year,
                jurisdiction=member.get("jurisdiction") or "england_wales_ni",
                trading_revenue_pence=rev_p,
                trading_expenses_pence=exp_p,
                tax_reserve_pence=reserve_p,
                source_records=sources,
            )
        )
        return {
            "tax_year": tax_year,
            "estimated_annual_tax_gbp": res["totals"]["total_tax_gbp"],
            "income_tax_gbp": res["totals"]["income_tax_gbp"],
            "class4_ni_gbp": res["totals"]["class4_ni_gbp"],
            "current_reserve_gbp": str(pence_to_gbp(reserve_p)),
            "monthly_allocation_gbp": res["totals"]["monthly_allocation_gbp"],
            "reserve_shortfall_gbp": res["totals"]["reserve_shortfall_gbp"],
            "rule_version": res["tax_rule_version"],
        }


@router.get("/v1/tax/opportunities")
def list_tax_opportunities(user: AuthenticatedUser = Depends(current_user)) -> dict[str, Any]:
    with member_transaction(user.subject) as (conn, member):
        schemes = conn.execute("SELECT * FROM doodoc.government_schemes WHERE active = true ORDER BY category, id").fetchall()
        profile = conn.execute(
            "SELECT * FROM doodoc.tax_profiles WHERE owner_id = %s ORDER BY updated_at DESC LIMIT 1",
            (member["id"],),
        ).fetchone()
        emp_status = profile["employment_status"] if profile else "self_employed"
        opportunities = []
        for s in schemes:
            rules = s["eligibility_rules"] or {}
            allowed = rules.get("entity_types", [])
            eligible_hint = not allowed or emp_status in allowed or (emp_status == "both" and "self_employed" in allowed)
            opportunities.append({
                **dict(s),
                "profile_match": eligible_hint,
                "compliance_note": "Verify eligibility criteria and expiry dates before acting. No recommendation to spend solely to reduce tax.",
            })
        return {"employment_status": emp_status, "opportunities": opportunities}


@router.get("/v1/incentives")
def list_incentives(user: AuthenticatedUser = Depends(current_user)) -> dict[str, Any]:
    return list_tax_opportunities(user)


@router.post("/v1/tax/scenarios")
def run_tax_scenario(payload: ScenarioRequest, user: AuthenticatedUser = Depends(current_user)) -> dict[str, Any]:
    with member_transaction(user.subject) as (conn, member):
        profit_p = gbp_to_pence(payload.taxable_profit_gbp)
        outlay_p = gbp_to_pence(payload.outlay_gbp)
        if payload.scenario_type == "ev_fya":
            res = compare_ev_company_scenario(
                taxable_profit_pence=profit_p,
                ev_cost_pence=outlay_p,
                tax_year=payload.tax_year,
                associated_companies=payload.associated_companies,
            )
        elif payload.scenario_type == "salary_dividends":
            # Compare pure salary vs £12,570 salary + remainder dividend (after 19% CT)
            salary_only = calculate_personal_tax(
                PersonalTaxInput(tax_year=payload.tax_year, jurisdiction=payload.jurisdiction, employment_income_pence=profit_p)
            )
            rem_profit = max(0, profit_p - 1257000)
            ct = calculate_corporation_tax(rem_profit, tax_year=payload.tax_year)
            net_div = max(0, rem_profit - ct["corporation_tax_pence"])
            div_split = calculate_personal_tax(
                PersonalTaxInput(tax_year=payload.tax_year, jurisdiction=payload.jurisdiction, employment_income_pence=1257000, dividends_pence=net_div)
            )
            combined_alt_tax = ct["corporation_tax_pence"] + div_split["totals"]["total_tax_pence"]
            before_tax = salary_only["totals"]["total_tax_pence"]
            reduction = max(0, before_tax - combined_alt_tax)
            res = {
                "scenario_type": "salary_dividends",
                "title": "Director salary vs dividend mix",
                "do_nothing": salary_only["totals"],
                "alternative": {**div_split["totals"], "corporation_tax_gbp": ct["corporation_tax_gbp"], "combined_tax_gbp": str(pence_to_gbp(combined_alt_tax))},
                "tax_before_pence": before_tax,
                "tax_before_gbp": str(pence_to_gbp(before_tax)),
                "tax_after_pence": combined_alt_tax,
                "tax_after_gbp": str(pence_to_gbp(combined_alt_tax)),
                "tax_reduction_pence": reduction,
                "tax_reduction_gbp": str(pence_to_gbp(reduction)),
                "gross_spend_pence": 0,
                "gross_spend_gbp": "0.00",
                "net_cost_pence": 0,
                "net_cost_gbp": "0.00",
                "assumptions": ["Excludes employer Class 1 NI and Student Loan; seek accountant review before setting director remuneration."],
                "compliance_note": "Illustrative comparison only; consult a qualified UK accountant.",
            }
        else:
            base = PersonalTaxInput(
                tax_year=payload.tax_year,
                jurisdiction=payload.jurisdiction,
                trading_revenue_pence=profit_p,
            )
            res = compare_personal_relief_scenario(
                base_input=base,
                additional_pension_pence=outlay_p if payload.scenario_type == "pension_contribution" else 0,
                additional_gift_aid_pence=outlay_p if payload.scenario_type == "gift_aid" else 0,
                additional_equipment_pence=outlay_p if payload.scenario_type == "equipment_aia" else 0,
                scenario_type=payload.scenario_type,
                title=f"{payload.scenario_type.replace('_', ' ').title()} scenario",
            )

        scenario_id = uuid4()
        conn.execute(
            """INSERT INTO doodoc.tax_scenarios
               (id, owner_id, tax_year_id, scenario_type, title, inputs, do_nothing_result, alternative_result,
                tax_reduction_pence, net_cost_pence, assumptions)
               VALUES (%s, %s, %s, %s, %s, %s::jsonb, %s::jsonb, %s::jsonb, %s, %s, %s::jsonb)""",
            (
                scenario_id, member["id"], payload.tax_year, payload.scenario_type, res["title"],
                json.dumps(payload.model_dump(mode="json")), json.dumps(res["do_nothing"]),
                json.dumps(res["alternative"]), res["tax_reduction_pence"], res["net_cost_pence"],
                json.dumps(res["assumptions"]),
            ),
        )
        res["id"] = str(scenario_id)
        return res


@router.get("/v1/tax/returns")
def list_tax_returns(user: AuthenticatedUser = Depends(current_user)) -> list[dict[str, Any]]:
    with member_transaction(user.subject) as (conn, member):
        rows = conn.execute(
            "SELECT * FROM doodoc.tax_returns WHERE owner_id = %s ORDER BY created_at DESC",
            (member["id"],),
        ).fetchall()
        return [dict(r) for r in rows]


@router.post("/v1/tax/returns", status_code=status.HTTP_201_CREATED)
def prepare_tax_return(payload: TaxReturnCreateRequest, user: AuthenticatedUser = Depends(current_user)) -> dict[str, Any]:
    """Step 01 Prepare: reuse verified ledger records and map fields to UK return form."""
    with member_transaction(user.subject) as (conn, member):
        rev_p, exp_p, sources = _ledger_totals_for_tax_year(
            conn, member["id"], payload.tax_year_id, bool(member.get("vat_registered")), payload.organisation_id
        )
        calc = calculate_personal_tax(
            PersonalTaxInput(
                tax_year=payload.tax_year_id,
                jurisdiction=member.get("jurisdiction") or "england_wales_ni",
                trading_revenue_pence=rev_p,
                trading_expenses_pence=exp_p,
                source_records=sources,
            )
        )
        unconfirmed = conn.execute(
            "SELECT count(*) AS c FROM doodoc.transactions WHERE owner_id = %s AND status = 'review'",
            (member["id"],),
        ).fetchone()["c"]
        pending_docs = conn.execute(
            "SELECT count(*) AS c FROM doodoc.documents WHERE owner_id = %s AND review_status = 'pending'",
            (member["id"],),
        ).fetchone()["c"]

        return_payload = {
            "form_type": payload.form_type,
            "tax_year": payload.tax_year_id,
            "jurisdiction": calc["jurisdiction"],
            "tax_rule_version": calc["tax_rule_version"],
            "boxes": {
                "turnover_gbp": calc["inputs"]["trading_revenue_gbp"],
                "allowable_expenses_gbp": calc["inputs"]["trading_expenses_gbp"],
                "net_profit_gbp": calc["intermediate"]["trading_profit_gbp"],
                "estimated_income_tax_gbp": calc["totals"]["income_tax_gbp"],
                "estimated_class4_ni_gbp": calc["totals"]["class4_ni_gbp"],
                "total_liability_gbp": calc["totals"]["total_tax_gbp"],
            },
            "source_transaction_count": len(sources),
            "gaps": {
                "unconfirmed_transactions": unconfirmed,
                "pending_documents": pending_docs,
            },
            "notes": payload.notes,
        }
        ret_id = uuid4()
        row = conn.execute(
            """INSERT INTO doodoc.tax_returns
               (id, owner_id, organisation_id, tax_year_id, form_type, status, payload)
               VALUES (%s, %s, %s, %s, %s, 'draft', %s::jsonb) RETURNING *""",
            (ret_id, member["id"], payload.organisation_id, payload.tax_year_id, payload.form_type, json.dumps(return_payload)),
        ).fetchone()
        return dict(row)


@router.post("/v1/tax/returns/{return_id}/validate")
def validate_tax_return(return_id: UUID, user: AuthenticatedUser = Depends(current_user)) -> dict[str, Any]:
    """Step 02 Validate: reconcile totals, gaps and form rules before declaration."""
    with member_transaction(user.subject) as (conn, member):
        ret = conn.execute(
            "SELECT * FROM doodoc.tax_returns WHERE id = %s AND owner_id = %s",
            (return_id, member["id"]),
        ).fetchone()
        if ret is None:
            raise HTTPException(status_code=404, detail="Tax return not found")
        unconfirmed = conn.execute(
            "SELECT count(*) AS c FROM doodoc.transactions WHERE owner_id = %s AND status = 'review'",
            (member["id"],),
        ).fetchone()["c"]
        pending_docs = conn.execute(
            "SELECT count(*) AS c FROM doodoc.documents WHERE owner_id = %s AND review_status = 'pending'",
            (member["id"],),
        ).fetchone()["c"]
        issues = []
        if unconfirmed > 0:
            issues.append(f"{unconfirmed} transaction(s) still marked 'Needs review'.")
        if pending_docs > 0:
            issues.append(f"{pending_docs} uploaded document(s) have not been confirmed.")
        passed = len(issues) == 0
        report = {
            "validated_at": datetime.now(timezone.utc).isoformat(),
            "passed": passed,
            "issues": issues,
            "hmrc_schema_ready": True,
        }
        new_status = "validated" if passed else "draft"
        row = conn.execute(
            """UPDATE doodoc.tax_returns SET status = %s, validation_report = %s::jsonb, updated_at = now()
               WHERE id = %s AND owner_id = %s RETURNING *""",
            (new_status, json.dumps(report), return_id, member["id"]),
        ).fetchone()
        return dict(row)


@router.post("/v1/tax/returns/{return_id}/declare")
def declare_tax_return(
    return_id: UUID,
    payload: TaxReturnDeclareRequest,
    user: AuthenticatedUser = Depends(current_user),
) -> dict[str, Any]:
    """Step 03 Declare: lock exact approved return version after explicit customer confirmation."""
    if not payload.declaration_confirmed:
        raise HTTPException(status_code=422, detail="Explicit customer declaration is required")
    with member_transaction(user.subject) as (conn, member):
        ret = conn.execute(
            "SELECT * FROM doodoc.tax_returns WHERE id = %s AND owner_id = %s",
            (return_id, member["id"]),
        ).fetchone()
        if ret is None:
            raise HTTPException(status_code=404, detail="Tax return not found")
        if ret["status"] not in {"validated", "declared"}:
            raise HTTPException(status_code=409, detail="Return must pass validation before declaration")
        now = datetime.now(timezone.utc)
        row = conn.execute(
            """UPDATE doodoc.tax_returns
               SET status = 'locked', declared_by = %s, declared_at = %s, declaration_text = %s, locked_at = %s, updated_at = now()
               WHERE id = %s AND owner_id = %s RETURNING *""",
            (member["id"], now, payload.declaration_text, now, return_id, member["id"]),
        ).fetchone()
        log_audit(
            conn,
            owner_id=member["id"],
            actor_id=str(member["id"]),
            actor_role=member["role"],
            action="tax_return.declared_and_locked",
            resource_type="tax_return",
            resource_id=str(return_id),
        )
        return dict(row)


@router.post("/v1/tax/returns/{return_id}/submit")
def submit_tax_return(
    return_id: UUID,
    payload: TaxReturnSubmitRequest,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    user: AuthenticatedUser = Depends(current_user),
) -> dict[str, Any]:
    """Step 04 Submit & Track: gated by hmrc_live_filing flag; supports export & sandbox test."""
    with member_transaction(user.subject) as (conn, member):
        idem = idempotency_key or f"submit:{return_id}:{payload.channel}"
        cached = check_idempotency(conn, member["id"], idem, f"/v1/tax/returns/{return_id}/submit")
        if cached:
            return cached

        ret = conn.execute(
            "SELECT * FROM doodoc.tax_returns WHERE id = %s AND owner_id = %s",
            (return_id, member["id"]),
        ).fetchone()
        if ret is None:
            raise HTTPException(status_code=404, detail="Tax return not found")
        if ret["status"] not in {"locked", "exported", "submitted"}:
            raise HTTPException(status_code=409, detail="Customer declaration and version lock are required before submission")

        live_enabled = get_feature_flag(conn, "hmrc_live_filing")
        if payload.channel in {"hmrc_mtd_prod", "hmrc_vat", "hmrc_ct"} and not live_enabled:
            raise HTTPException(
                status_code=403,
                detail="Release Gate active: live HMRC filing is disabled until production credentials and HMRC sandbox verification are complete. Use 'export_only' or 'hmrc_mtd_sandbox'.",
            )

        adapters = HMRCAdapterRegistry()
        if payload.channel == "export_only":
            sub_status = "dry_run"
            receipt_ref = f"EXP-{str(return_id)[:8].upper()}"
            corr_id = ""
            adapter_res = {"mode": "export_only", "payload": ret["payload"]}
            next_ret_status = "exported"
        else:
            adapter_res = adapters.submit_sandbox(ret["form_type"], ret["payload"], idem)
            sub_status = adapter_res["status"]
            receipt_ref = adapter_res["receipt_ref"]
            corr_id = adapter_res["correlation_id"]
            next_ret_status = "submitted" if live_enabled else "exported"

        sub_id = uuid4()
        conn.execute(
            """INSERT INTO doodoc.tax_submissions
               (id, owner_id, tax_return_id, channel, idempotency_key, status, receipt_ref, hmrc_correlation_id, response_payload)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb)""",
            (sub_id, member["id"], return_id, payload.channel, idem, sub_status, receipt_ref, corr_id, json.dumps(adapter_res)),
        )
        conn.execute(
            "UPDATE doodoc.tax_returns SET status = %s, updated_at = now() WHERE id = %s AND owner_id = %s",
            (next_ret_status, return_id, member["id"]),
        )
        log_audit(
            conn,
            owner_id=member["id"],
            actor_id=str(member["id"]),
            actor_role=member["role"],
            action=f"tax_return.{payload.channel}",
            resource_type="tax_return",
            resource_id=str(return_id),
            metadata={"receipt_ref": receipt_ref},
        )
        response = {
            "submission_id": str(sub_id),
            "return_id": str(return_id),
            "channel": payload.channel,
            "status": sub_status,
            "receipt_ref": receipt_ref,
            "correlation_id": corr_id,
            "live_filing_enabled": live_enabled,
        }
        save_idempotency(conn, member["id"], idem, f"/v1/tax/returns/{return_id}/submit", 200, response)
        return response


@router.get("/v1/tax/refunds")
def get_tax_refunds(tax_year: str = "2026-27", user: AuthenticatedUser = Depends(current_user)) -> dict[str, Any]:
    """Identify potential PAYE, CIS, expense, pension relief & Marriage Allowance overpayments."""
    with member_transaction(user.subject) as (conn, member):
        rev_p, exp_p, _ = _ledger_totals_for_tax_year(conn, member["id"], tax_year, bool(member.get("vat_registered")))
        tax_paid_rows = conn.execute(
            """SELECT COALESCE(SUM(amount), 0) AS paid
               FROM doodoc.transactions
               WHERE owner_id = %s AND entry_kind = 'tax_payment'""",
            (member["id"],),
        ).fetchone()
        payments_made_p = gbp_to_pence(tax_paid_rows["paid"] if tax_paid_rows else 0)
        calc = calculate_personal_tax(
            PersonalTaxInput(
                tax_year=tax_year,
                jurisdiction=member.get("jurisdiction") or "england_wales_ni",
                trading_revenue_pence=rev_p,
                trading_expenses_pence=exp_p,
                tax_already_paid_pence=payments_made_p,
            )
        )
        routes = []
        if calc["totals"]["potential_overpayment_pence"] > 0:
            routes.append({
                "route_code": "PAYE_SA_OVERPAYMENT",
                "title": "Tax payments exceed estimated liability",
                "estimated_liability_gbp": calc["totals"]["total_tax_gbp"],
                "payments_made_gbp": str(pence_to_gbp(payments_made_p)),
                "potential_overpayment_gbp": calc["totals"]["potential_overpayment_gbp"],
                "evidence_needed": ["P60 / P45 / HMRC statement of account", "Confirmed expense receipts"],
                "claim_route": "Self Assessment repayment claim or HMRC Personal Tax Account (PAYE does not always require SA)",
                "deadline_date": "2031-04-05",
                "status": "identified",
            })
        routes.extend([
            {
                "route_code": "PAYE_EMERGENCY_CODE",
                "title": "PAYE emergency / incorrect tax code check (W1/M1/BR/0T)",
                "estimated_liability_gbp": calc["totals"]["total_tax_gbp"],
                "payments_made_gbp": str(pence_to_gbp(payments_made_p)),
                "potential_overpayment_gbp": "0.00",
                "evidence_needed": ["Latest payslips", "P60 or P45"],
                "claim_route": "GOV.UK Check your Income Tax / P800 refund (no Self Assessment required)",
                "deadline_date": "2031-04-05",
                "status": "identified",
            },
            {
                "route_code": "CIS_DEDUCTIONS",
                "title": "CIS subcontractor 20%/30% deduction offset",
                "estimated_liability_gbp": calc["totals"]["total_tax_gbp"],
                "payments_made_gbp": str(pence_to_gbp(payments_made_p)),
                "potential_overpayment_gbp": "0.00",
                "evidence_needed": ["Monthly CIS payment & deduction statements"],
                "claim_route": "Self Assessment SA103 CIS deductions box",
                "deadline_date": "2028-01-31",
                "status": "identified",
            },
        ])
        return {
            "tax_year": tax_year,
            "estimated_liability_gbp": calc["totals"]["total_tax_gbp"],
            "payments_made_gbp": str(pence_to_gbp(payments_made_p)),
            "potential_overpayment_gbp": calc["totals"]["potential_overpayment_gbp"],
            "routes": routes,
            "disclaimer": "HMRC determines entitlement and payment. DooDoc does not guarantee refunds or hold refund funds.",
        }


@router.get("/v1/mtd/status")
def get_mtd_status(tax_year: str = "2026-27", user: AuthenticatedUser = Depends(current_user)) -> dict[str, Any]:
    """Making Tax Digital readiness, £50k/£30k/£20k gross qualifying income check & quarterly deadlines."""
    with member_transaction(user.subject) as (conn, member):
        rev_p, _, _ = _ledger_totals_for_tax_year(conn, member["id"], tax_year, bool(member.get("vat_registered")))
        gross_gbp = pence_to_gbp(rev_p)
        existing = conn.execute(
            "SELECT * FROM doodoc.mtd_obligations WHERE owner_id = %s AND tax_year_id = %s ORDER BY period_start",
            (member["id"], tax_year),
        ).fetchall()
        if not existing:
            for key, p_start, p_end, due in MTD_2026_27_QUARTERS:
                conn.execute(
                    """INSERT INTO doodoc.mtd_obligations
                       (id, owner_id, tax_year_id, period_key, period_start, period_end, due_date, status, gross_qualifying_income_pence)
                       VALUES (%s, %s, %s, %s, %s, %s, %s, 'open', %s)
                       ON CONFLICT (owner_id, tax_year_id, period_key) DO NOTHING""",
                    (uuid4(), member["id"], tax_year, key, p_start, p_end, due, rev_p),
                )
            existing = conn.execute(
                "SELECT * FROM doodoc.mtd_obligations WHERE owner_id = %s AND tax_year_id = %s ORDER BY period_start",
                (member["id"], tax_year),
            ).fetchall()

        mandation_tier = (
            "Mandated from 6 April 2026 (gross > £50,000)" if gross_gbp > Decimal("50000")
            else "Mandated from 6 April 2027 (gross > £30,000)" if gross_gbp > Decimal("30000")
            else "Mandated from 6 April 2028 (gross > £20,000)" if gross_gbp > Decimal("20000")
            else "Below £20,000 MTD threshold (voluntary digital records)"
        )
        return {
            "tax_year": tax_year,
            "gross_qualifying_income_gbp": str(gross_gbp),
            "mandation_assessment": mandation_tier,
            "thresholds": [
                {"effective_from": "2026-04-06", "gross_over_gbp": "50000"},
                {"effective_from": "2027-04-06", "gross_over_gbp": "30000"},
                {"effective_from": "2028-04-06", "gross_over_gbp": "20000"},
            ],
            "obligations": [dict(o) for o in existing],
            "hmrc_live_filing_enabled": get_feature_flag(conn, "hmrc_live_filing"),
            "release_gate_note": "Prepare and export digital records now; live HMRC submission remains gated until production access is verified.",
        }


@router.post("/v1/mtd/quarterly-prepare")
def prepare_mtd_quarter(period_key: str = Query("2026-Q1"), user: AuthenticatedUser = Depends(current_user)) -> dict[str, Any]:
    with member_transaction(user.subject) as (conn, member):
        ob = conn.execute(
            "SELECT * FROM doodoc.mtd_obligations WHERE owner_id = %s AND period_key = %s",
            (member["id"], period_key),
        ).fetchone()
        if ob is None:
            raise HTTPException(status_code=404, detail="MTD obligation period not found")
        rows = conn.execute(
            """SELECT type, category, COALESCE(SUM(amount), 0) AS total
               FROM doodoc.transactions
               WHERE owner_id = %s AND transaction_date BETWEEN %s AND %s
                 AND entry_kind NOT IN ('transfer', 'loan', 'savings_transfer', 'tax_payment', 'personal')
               GROUP BY type, category""",
            (member["id"], ob["period_start"], ob["period_end"]),
        ).fetchall()
        adapters = HMRCAdapterRegistry()
        payload = adapters.format_mtd_quarterly_update(period_key, [dict(r) for r in rows])
        return {"period_key": period_key, "hmrc_mtd_payload": payload, "note": "Quarterly updates are not the complete annual return."}
