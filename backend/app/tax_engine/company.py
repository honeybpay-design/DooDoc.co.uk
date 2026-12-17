"""Deterministic Corporation Tax, Capital Gains Tax & VAT engine."""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from .rules import get_rule_set, pct_of_pence, pence_to_gbp


def calculate_corporation_tax(
    taxable_profit_pence: int,
    *,
    tax_year: str = "2026-27",
    associated_companies: int = 0,
    augmented_profits_pence: int | None = None,
    capital_allowance_deduction_pence: int = 0,
) -> dict[str, Any]:
    """UK Corporation Tax with 19% small profits rate, 25% main rate & 3/200 marginal relief."""
    rs = get_rule_set(tax_year)
    adjusted_profit = max(0, taxable_profit_pence - max(0, capital_allowance_deduction_pence))
    divisor = 1 + max(0, associated_companies)
    lower = rs.ct_lower_limit_pence // divisor
    upper = rs.ct_upper_limit_pence // divisor
    aug = adjusted_profit if augmented_profits_pence is None else max(adjusted_profit, augmented_profits_pence)

    if adjusted_profit == 0:
        tax = 0
        band = "No profit"
        marginal_relief = 0
    elif aug <= lower:
        tax = pct_of_pence(adjusted_profit, rs.ct_small_profits_rate)
        band = "Small profits rate (19%)"
        marginal_relief = 0
    elif aug >= upper:
        tax = pct_of_pence(adjusted_profit, rs.ct_main_rate)
        band = "Main rate (25%)"
        marginal_relief = 0
    else:
        main_tax = Decimal(adjusted_profit) * rs.ct_main_rate
        # Marginal Relief = (U - A) * (P / A) * 3/200
        ratio = Decimal(adjusted_profit) / Decimal(aug) if aug > 0 else Decimal("1")
        relief_dec = (Decimal(upper - aug) * ratio * rs.ct_marginal_fraction).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        marginal_relief = int(max(Decimal(0), relief_dec))
        tax = int(main_tax.quantize(Decimal("1"), rounding=ROUND_HALF_UP)) - marginal_relief
        band = "Marginal relief (19%–25%)"

    return {
        "tax_year": rs.tax_year,
        "tax_rule_version": rs.version_tag,
        "engine_family": "company_assets",
        "adjusted_profit_pence": adjusted_profit,
        "adjusted_profit_gbp": str(pence_to_gbp(adjusted_profit)),
        "band": band,
        "marginal_relief_pence": marginal_relief,
        "marginal_relief_gbp": str(pence_to_gbp(marginal_relief)),
        "corporation_tax_pence": tax,
        "corporation_tax_gbp": str(pence_to_gbp(tax)),
    }


def calculate_capital_gains_tax(
    total_gains_pence: int,
    total_losses_pence: int = 0,
    *,
    tax_year: str = "2026-27",
    remaining_basic_band_pence: int = 3770000,
) -> dict[str, Any]:
    rs = get_rule_set(tax_year)
    net_gain = max(0, total_gains_pence - max(0, total_losses_pence))
    taxable_gain = max(0, net_gain - rs.cgt_exempt_pence)
    basic_part = min(taxable_gain, max(0, remaining_basic_band_pence))
    higher_part = max(0, taxable_gain - basic_part)
    tax = pct_of_pence(basic_part, rs.cgt_basic_rate) + pct_of_pence(higher_part, rs.cgt_higher_rate)
    return {
        "tax_year": rs.tax_year,
        "tax_rule_version": rs.version_tag,
        "net_gain_gbp": str(pence_to_gbp(net_gain)),
        "annual_exempt_amount_gbp": str(pence_to_gbp(rs.cgt_exempt_pence)),
        "taxable_gain_gbp": str(pence_to_gbp(taxable_gain)),
        "cgt_pence": tax,
        "cgt_gbp": str(pence_to_gbp(tax)),
    }
