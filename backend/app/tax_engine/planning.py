"""Deterministic tax planning scenarios (Do-Nothing vs Alternative)."""

from __future__ import annotations

from typing import Any

from .company import calculate_corporation_tax
from .personal import PersonalTaxInput, calculate_personal_tax
from .rules import Jurisdiction, pence_to_gbp


def compare_ev_company_scenario(
    *,
    taxable_profit_pence: int,
    ev_cost_pence: int,
    tax_year: str = "2026-27",
    associated_companies: int = 0,
) -> dict[str, Any]:
    """Compare do-nothing vs qualifying new EV purchase with 100% FYA (Blueprint §11)."""
    do_nothing = calculate_corporation_tax(
        taxable_profit_pence,
        tax_year=tax_year,
        associated_companies=associated_companies,
    )
    alternative = calculate_corporation_tax(
        taxable_profit_pence,
        tax_year=tax_year,
        associated_companies=associated_companies,
        capital_allowance_deduction_pence=ev_cost_pence,
    )
    tax_reduction = max(0, do_nothing["corporation_tax_pence"] - alternative["corporation_tax_pence"])
    net_cost = max(0, ev_cost_pence - tax_reduction)
    return {
        "scenario_type": "ev_fya",
        "title": "Qualifying zero-emission EV (100% First-Year Allowance)",
        "do_nothing": do_nothing,
        "alternative": alternative,
        "tax_before_pence": do_nothing["corporation_tax_pence"],
        "tax_before_gbp": do_nothing["corporation_tax_gbp"],
        "tax_after_pence": alternative["corporation_tax_pence"],
        "tax_after_gbp": alternative["corporation_tax_gbp"],
        "tax_reduction_pence": tax_reduction,
        "tax_reduction_gbp": str(pence_to_gbp(tax_reduction)),
        "gross_spend_pence": ev_cost_pence,
        "gross_spend_gbp": str(pence_to_gbp(ev_cost_pence)),
        "net_cost_pence": net_cost,
        "net_cost_gbp": str(pence_to_gbp(net_cost)),
        "assumptions": [
            "Qualifying new and unused zero-emission electric vehicle",
            "Full accounting period with eligible 100% First-Year Allowance",
            "Excludes VAT, Benefit-in-Kind, finance, running costs, grants and disposal balancing charges",
        ],
        "compliance_note": "Scenario comparison for planning only. Do not spend solely to reduce tax.",
    }


def compare_personal_relief_scenario(
    *,
    base_input: PersonalTaxInput,
    additional_pension_pence: int = 0,
    additional_gift_aid_pence: int = 0,
    additional_equipment_pence: int = 0,
    scenario_type: str = "pension_or_equipment",
    title: str = "Personal tax planning comparison",
) -> dict[str, Any]:
    do_nothing = calculate_personal_tax(base_input)
    alt_inp = PersonalTaxInput(
        tax_year=base_input.tax_year,
        jurisdiction=base_input.jurisdiction,
        employment_income_pence=base_input.employment_income_pence,
        trading_revenue_pence=base_input.trading_revenue_pence,
        trading_expenses_pence=base_input.trading_expenses_pence + max(0, additional_equipment_pence),
        trading_adjustments_pence=base_input.trading_adjustments_pence,
        property_revenue_pence=base_input.property_revenue_pence,
        property_expenses_pence=base_input.property_expenses_pence,
        savings_interest_pence=base_input.savings_interest_pence,
        dividends_pence=base_input.dividends_pence,
        pension_gross_pence=base_input.pension_gross_pence + max(0, additional_pension_pence),
        gift_aid_gross_pence=base_input.gift_aid_gross_pence + max(0, additional_gift_pence),
        tax_already_paid_pence=base_input.tax_already_paid_pence,
        payments_on_account_pence=base_input.payments_on_account_pence,
        tax_reserve_pence=base_input.tax_reserve_pence,
        use_trading_allowance=base_input.use_trading_allowance,
        use_property_allowance=base_input.use_property_allowance,
        student_loan_plan=base_input.student_loan_plan,
        marriage_allowance_role=base_input.marriage_allowance_role,
    )
    alternative = calculate_personal_tax(alt_inp)
    before = do_nothing["totals"]["total_tax_pence"]
    after = alternative["totals"]["total_tax_pence"]
    reduction = max(0, before - after)
    gross_outlay = max(0, additional_pension_pence) + max(0, additional_gift_aid_pence) + max(0, additional_equipment_pence)
    net_cost = max(0, gross_outlay - reduction)
    return {
        "scenario_type": scenario_type,
        "title": title,
        "do_nothing": do_nothing["totals"],
        "alternative": alternative["totals"],
        "tax_before_pence": before,
        "tax_before_gbp": str(pence_to_gbp(before)),
        "tax_after_pence": after,
        "tax_after_gbp": str(pence_to_gbp(after)),
        "tax_reduction_pence": reduction,
        "tax_reduction_gbp": str(pence_to_gbp(reduction)),
        "gross_spend_pence": gross_outlay,
        "gross_spend_gbp": str(pence_to_gbp(gross_outlay)),
        "net_cost_pence": net_cost,
        "net_cost_gbp": str(pence_to_gbp(net_cost)),
        "assumptions": [
            "ISA contributions are NOT deductible from salary or trading profit",
            "Regulated pension/investment selection requires an FCA-authorised adviser",
        ],
        "compliance_note": "Scenario comparison for education and planning only; not regulated financial or pension advice.",
    }
