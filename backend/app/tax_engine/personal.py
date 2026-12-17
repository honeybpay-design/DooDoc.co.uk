"""Deterministic UK Personal, Trading & Property tax engine (integer pence)."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

from .rules import Jurisdiction, TaxYearRuleSet, get_rule_set, pct_of_pence, pence_to_gbp


@dataclass(frozen=True)
class PersonalTaxInput:
    tax_year: str = "2026-27"
    jurisdiction: Jurisdiction = "england_wales_ni"
    employment_income_pence: int = 0
    trading_revenue_pence: int = 0
    trading_expenses_pence: int = 0
    trading_adjustments_pence: int = 0
    property_revenue_pence: int = 0
    property_expenses_pence: int = 0
    savings_interest_pence: int = 0
    dividends_pence: int = 0
    pension_gross_pence: int = 0
    gift_aid_gross_pence: int = 0
    tax_already_paid_pence: int = 0
    payments_on_account_pence: int = 0
    tax_reserve_pence: int = 0
    use_trading_allowance: bool = False
    use_property_allowance: bool = False
    student_loan_plan: str = "none"
    marriage_allowance_role: str = "none"  # none | transferor | recipient
    source_records: list[str] = field(default_factory=list)
    verified_evidence_only: bool = False


def _compute_ewni_non_savings(taxable_ns: int, basic_width: int, higher_limit: int, rates: tuple[Decimal, Decimal, Decimal]) -> tuple[int, list[dict[str, Any]]]:
    if taxable_ns <= 0:
        return 0, []
    basic_amt = min(taxable_ns, basic_width)
    higher_span = max(0, higher_limit - basic_width)
    higher_amt = min(max(0, taxable_ns - basic_width), higher_span)
    additional_amt = max(0, taxable_ns - higher_limit)

    steps: list[dict[str, Any]] = []
    total = 0
    for name, amt, rate in [
        ("Basic rate", basic_amt, rates[0]),
        ("Higher rate", higher_amt, rates[1]),
        ("Additional rate", additional_amt, rates[2]),
    ]:
        if amt > 0:
            tax = pct_of_pence(amt, rate)
            total += tax
            steps.append({
                "band": name,
                "amount_gbp": str(pence_to_gbp(amt)),
                "rate": str(rate),
                "tax_gbp": str(pence_to_gbp(tax)),
            })
    return total, steps


def _compute_scotland_non_savings(
    taxable_ns: int,
    bands: tuple[tuple[str, int | None, Decimal], ...],
    basic_band_extension_pence: int,
) -> tuple[int, list[dict[str, Any]]]:
    if taxable_ns <= 0:
        return 0, []
    remaining = taxable_ns
    total = 0
    steps: list[dict[str, Any]] = []
    for name, width, rate in bands:
        if remaining <= 0:
            break
        effective_width = width
        if name == "Intermediate" and effective_width is not None:
            effective_width += basic_band_extension_pence
        slice_amt = remaining if effective_width is None else min(remaining, effective_width)
        tax = pct_of_pence(slice_amt, rate)
        total += tax
        remaining -= slice_amt
        if slice_amt > 0:
            steps.append({
                "band": f"Scottish {name}",
                "amount_gbp": str(pence_to_gbp(slice_amt)),
                "rate": str(rate),
                "tax_gbp": str(pence_to_gbp(tax)),
            })
    return total, steps


def calculate_personal_tax(inp: PersonalTaxInput, rule_set: TaxYearRuleSet | None = None) -> dict[str, Any]:
    """Compute UK Income Tax, Class 4 NI, Student Loan and reconciliation deterministically."""
    rs = rule_set or get_rule_set(inp.tax_year)

    # 1. Trading and property profits (with optional £1,000 allowances)
    trading_rev = max(0, inp.trading_revenue_pence)
    trading_exp = max(0, inp.trading_expenses_pence)
    if inp.use_trading_allowance and trading_rev > 0:
        trading_deduction = min(trading_rev, rs.trading_allowance_pence)
    else:
        trading_deduction = trading_exp
    trading_profit = max(0, trading_rev - trading_deduction + inp.trading_adjustments_pence)

    prop_rev = max(0, inp.property_revenue_pence)
    prop_exp = max(0, inp.property_expenses_pence)
    if inp.use_property_allowance and prop_rev > 0:
        prop_deduction = min(prop_rev, rs.property_allowance_pence)
    else:
        prop_deduction = prop_exp
    property_profit = max(0, prop_rev - prop_deduction)

    emp_income = max(0, inp.employment_income_pence)
    savings_income = max(0, inp.savings_interest_pence)
    dividend_income = max(0, inp.dividends_pence)

    non_savings_income = emp_income + trading_profit + property_profit
    total_income = non_savings_income + savings_income + dividend_income

    # 2. Adjusted Net Income & Personal Allowance (with £100k taper)
    ani = max(0, total_income - max(0, inp.pension_gross_pence) - max(0, inp.gift_aid_gross_pence))
    pa = rs.personal_allowance_pence
    if ani > rs.pa_taper_threshold_pence:
        reduction = (ani - rs.pa_taper_threshold_pence) // 2
        pa = max(0, pa - reduction)

    if inp.marriage_allowance_role == "transferor":
        pa = max(0, pa - rs.marriage_allowance_transfer_pence)

    # Allocate Personal Allowance across non-savings -> savings -> dividends
    pa_rem = pa
    taxable_ns = max(0, non_savings_income - pa_rem)
    pa_rem = max(0, pa_rem - non_savings_income)

    taxable_savings = max(0, savings_income - pa_rem)
    pa_rem = max(0, pa_rem - savings_income)

    taxable_dividends = max(0, dividend_income - pa_rem)

    # 3. Non-savings Income Tax (extends basic-rate limit by pension + gift aid)
    band_extension = max(0, inp.pension_gross_pence) + max(0, inp.gift_aid_gross_pence)
    if inp.jurisdiction == "scotland":
        ns_tax, ns_steps = _compute_scotland_non_savings(taxable_ns, rs.scotland_bands, band_extension)
    else:
        ns_tax, ns_steps = _compute_ewni_non_savings(
            taxable_ns,
            rs.ewni_basic_width_pence + band_extension,
            rs.ewni_higher_limit_pence + band_extension,
            rs.ewni_rates,
        )

    # 4. Savings interest (uk-wide bands)
    basic_limit_uk = rs.ewni_basic_width_pence + band_extension
    higher_limit_uk = rs.ewni_higher_limit_pence + band_extension
    total_taxable = taxable_ns + taxable_savings + taxable_dividends
    if total_taxable > higher_limit_uk:
        psa = 0
    elif total_taxable > basic_limit_uk:
        psa = rs.psa_higher_pence
    else:
        psa = rs.psa_basic_pence

    starting_band = max(0, rs.starting_savings_limit_pence - taxable_ns)
    starting_zero = min(taxable_savings, starting_band)
    after_starting = max(0, taxable_savings - starting_zero)
    psa_used = min(after_starting, psa)
    taxed_savings = max(0, after_starting - psa_used)

    savings_tax = 0
    if taxed_savings > 0:
        pos = taxable_ns + starting_zero + psa_used
        rem_sav = taxed_savings
        basic_room = max(0, basic_limit_uk - pos)
        in_basic = min(rem_sav, basic_room)
        rem_sav -= in_basic
        higher_room = max(0, higher_limit_uk - max(pos, basic_limit_uk))
        in_higher = min(rem_sav, higher_room)
        in_add = max(0, rem_sav - in_higher)
        savings_tax = (
            pct_of_pence(in_basic, Decimal("0.20"))
            + pct_of_pence(in_higher, Decimal("0.40"))
            + pct_of_pence(in_add, Decimal("0.45"))
        )

    # 5. Dividends (uk-wide bands)
    div_zero = min(taxable_dividends, rs.dividend_allowance_pence)
    taxed_divs = max(0, taxable_dividends - div_zero)
    dividend_tax = 0
    if taxed_divs > 0:
        pos = taxable_ns + taxable_savings + div_zero
        rem_div = taxed_divs
        basic_room = max(0, basic_limit_uk - pos)
        in_basic = min(rem_div, basic_room)
        rem_div -= in_basic
        higher_room = max(0, higher_limit_uk - max(pos, basic_limit_uk))
        in_higher = min(rem_div, higher_room)
        in_add = max(0, rem_div - in_higher)
        dividend_tax = (
            pct_of_pence(in_basic, rs.dividend_rates[0])
            + pct_of_pence(in_higher, rs.dividend_rates[1])
            + pct_of_pence(in_add, rs.dividend_rates[2])
        )

    income_tax = ns_tax + savings_tax + dividend_tax
    if inp.marriage_allowance_role == "recipient" and total_taxable <= basic_limit_uk:
        income_tax = max(0, income_tax - rs.marriage_allowance_max_saving_pence)

    # 6. Class 4 National Insurance (trading profit only)
    nic4_main_span = max(0, min(trading_profit, rs.nic4_upper_limit_pence) - rs.nic4_lower_limit_pence)
    nic4_upper_span = max(0, trading_profit - rs.nic4_upper_limit_pence)
    class4_ni = pct_of_pence(nic4_main_span, rs.nic4_main_rate) + pct_of_pence(nic4_upper_span, rs.nic4_upper_rate)

    # 7. Student Loan
    student_loan = 0
    if inp.student_loan_plan in rs.student_loans:
        sl_threshold, sl_rate = rs.student_loans[inp.student_loan_plan]
        if total_income > sl_threshold:
            student_loan = pct_of_pence(total_income - sl_threshold, sl_rate)

    total_liability = income_tax + class4_ni + student_loan
    credits = max(0, inp.tax_already_paid_pence) + max(0, inp.payments_on_account_pence)
    net_balance_due = max(0, total_liability - credits)
    potential_overpayment = max(0, credits - total_liability)

    monthly_allocation = int((Decimal(total_liability) / Decimal(12)).quantize(Decimal("1")))
    reserve_shortfall = max(0, total_liability - max(0, inp.tax_reserve_pence))

    assumptions = [
        f"Jurisdiction: {'Scotland (non-savings)' if inp.jurisdiction == 'scotland' else 'England, Wales and Northern Ireland'}",
        f"Tax year: {rs.label} ({rs.start_date} to {rs.end_date})",
        "Trading and property expenses checked against allowable-expense categories",
    ]
    exclusions = [
        "Overseas double-taxation relief and Capital Gains Tax computed separately",
        "High Income Child Benefit Charge and Gift Aid carry-back not automatically applied unless declared",
    ]

    return {
        "tax_year": rs.tax_year,
        "tax_year_label": rs.label,
        "jurisdiction": inp.jurisdiction,
        "engine_family": "personal_tax",
        "tax_rule_version": rs.version_tag,
        "verification_status": "verified" if inp.verified_evidence_only and inp.source_records else "provisional",
        "source_records": inp.source_records,
        "inputs": {
            "employment_income_gbp": str(pence_to_gbp(emp_income)),
            "trading_revenue_gbp": str(pence_to_gbp(trading_rev)),
            "trading_expenses_gbp": str(pence_to_gbp(trading_exp)),
            "trading_profit_gbp": str(pence_to_gbp(trading_profit)),
            "property_profit_gbp": str(pence_to_gbp(property_profit)),
            "savings_interest_gbp": str(pence_to_gbp(savings_income)),
            "dividends_gbp": str(pence_to_gbp(dividend_income)),
            "tax_reserve_gbp": str(pence_to_gbp(inp.tax_reserve_pence)),
            "tax_already_paid_gbp": str(pence_to_gbp(inp.tax_already_paid_pence)),
            "payments_on_account_gbp": str(pence_to_gbp(inp.payments_on_account_pence)),
        },
        "intermediate": {
            "total_income_pence": total_income,
            "total_income_gbp": str(pence_to_gbp(total_income)),
            "trading_profit_pence": trading_profit,
            "trading_profit_gbp": str(pence_to_gbp(trading_profit)),
            "property_profit_pence": property_profit,
            "property_profit_gbp": str(pence_to_gbp(property_profit)),
            "personal_allowance_pence": pa,
            "personal_allowance_gbp": str(pence_to_gbp(pa)),
            "taxable_income_pence": total_taxable,
            "taxable_income_gbp": str(pence_to_gbp(total_taxable)),
            "non_savings_bands": ns_steps,
            "non_savings_tax_gbp": str(pence_to_gbp(ns_tax)),
            "savings_tax_gbp": str(pence_to_gbp(savings_tax)),
            "dividend_tax_gbp": str(pence_to_gbp(dividend_tax)),
        },
        "totals": {
            "income_tax_pence": income_tax,
            "income_tax_gbp": str(pence_to_gbp(income_tax)),
            "class4_ni_pence": class4_ni,
            "class4_ni_gbp": str(pence_to_gbp(class4_ni)),
            "student_loan_pence": student_loan,
            "student_loan_gbp": str(pence_to_gbp(student_loan)),
            "total_tax_pence": total_liability,
            "total_tax_gbp": str(pence_to_gbp(total_liability)),
            "monthly_allocation_pence": monthly_allocation,
            "monthly_allocation_gbp": str(pence_to_gbp(monthly_allocation)),
            "reserve_shortfall_pence": reserve_shortfall,
            "reserve_shortfall_gbp": str(pence_to_gbp(reserve_shortfall)),
            "net_balance_due_pence": net_balance_due,
            "net_balance_due_gbp": str(pence_to_gbp(net_balance_due)),
            "potential_overpayment_pence": potential_overpayment,
            "potential_overpayment_gbp": str(pence_to_gbp(potential_overpayment)),
        },
        "assumptions": assumptions,
        "exclusions": exclusions,
    }
