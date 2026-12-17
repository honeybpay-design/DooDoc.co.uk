"""Versioned deterministic UK tax rules and integer-pence helpers.

No generative AI is used anywhere in tax calculation.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from typing import Literal

Jurisdiction = Literal["england_wales_ni", "scotland"]

PENNY = Decimal("0.01")


def gbp_to_pence(value: Decimal | int | float | str) -> int:
    """Convert a GBP amount to exact integer pence using ROUND_HALF_UP."""
    dec = Decimal(str(value or 0)).quantize(PENNY, rounding=ROUND_HALF_UP)
    return int((dec * 100).to_integral_value(rounding=ROUND_HALF_UP))


def pence_to_gbp(pence: int) -> Decimal:
    """Convert integer pence back to a 2-decimal GBP Decimal."""
    return (Decimal(pence) / Decimal(100)).quantize(PENNY, rounding=ROUND_HALF_UP)


def pct_of_pence(pence: int, rate: Decimal) -> int:
    """Multiply integer pence by a Decimal rate and round to nearest penny."""
    if pence <= 0:
        return 0
    return int((Decimal(pence) * rate).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


@dataclass(frozen=True)
class TaxYearRuleSet:
    tax_year: str
    label: str
    start_date: str
    end_date: str
    version_tag: str
    personal_allowance_pence: int
    pa_taper_threshold_pence: int
    marriage_allowance_transfer_pence: int
    marriage_allowance_max_saving_pence: int
    trading_allowance_pence: int
    property_allowance_pence: int
    # England, Wales & NI non-savings bands (widths after PA)
    ewni_basic_width_pence: int
    ewni_higher_limit_pence: int
    ewni_rates: tuple[Decimal, Decimal, Decimal]  # 20%, 40%, 45%
    # Scotland non-savings bands (widths after PA, None = unlimited top band)
    scotland_bands: tuple[tuple[str, int | None, Decimal], ...]
    # Class 4 National Insurance
    nic4_lower_limit_pence: int
    nic4_upper_limit_pence: int
    nic4_main_rate: Decimal
    nic4_upper_rate: Decimal
    # Savings & Dividends
    psa_basic_pence: int
    psa_higher_pence: int
    starting_savings_limit_pence: int
    dividend_allowance_pence: int
    dividend_rates: tuple[Decimal, Decimal, Decimal]  # 8.75%, 33.75%, 39.35%
    # Corporation Tax
    ct_small_profits_rate: Decimal
    ct_main_rate: Decimal
    ct_lower_limit_pence: int
    ct_upper_limit_pence: int
    ct_marginal_fraction: Decimal  # 3/200 = 0.015
    # Capital Gains Tax
    cgt_exempt_pence: int
    cgt_basic_rate: Decimal
    cgt_higher_rate: Decimal
    # MTD threshold (gross qualifying income)
    mtd_gross_threshold_pence: int
    # Student loan thresholds (annual pence) and rates
    student_loans: dict[str, tuple[int, Decimal]]


_BASE_STUDENT_LOANS_2026 = {
    "plan_1": (2606500, Decimal("0.09")),
    "plan_2": (2847000, Decimal("0.09")),
    "plan_4": (3274500, Decimal("0.09")),
    "plan_5": (2500000, Decimal("0.09")),
    "postgraduate": (2100000, Decimal("0.06")),
}

_SCOTLAND_BANDS_2026 = (
    ("Starter", 282700, Decimal("0.19")),
    ("Basic", 1183000, Decimal("0.20")),
    ("Intermediate", 1614300, Decimal("0.21")),
    ("Higher", 3163000, Decimal("0.42")),
    ("Advanced", 5014000, Decimal("0.45")),
    ("Top", None, Decimal("0.48")),
)


RULE_SETS: dict[str, TaxYearRuleSet] = {
    "2024-25": TaxYearRuleSet(
        tax_year="2024-25",
        label="2024/25",
        start_date="2024-04-06",
        end_date="2025-04-05",
        version_tag="2024-25.1",
        personal_allowance_pence=1257000,
        pa_taper_threshold_pence=10000000,
        marriage_allowance_transfer_pence=126000,
        marriage_allowance_max_saving_pence=25200,
        trading_allowance_pence=100000,
        property_allowance_pence=100000,
        ewni_basic_width_pence=3770000,
        ewni_higher_limit_pence=12514000,
        ewni_rates=(Decimal("0.20"), Decimal("0.40"), Decimal("0.45")),
        scotland_bands=_SCOTLAND_BANDS_2026,
        nic4_lower_limit_pence=1257000,
        nic4_upper_limit_pence=5027000,
        nic4_main_rate=Decimal("0.06"),
        nic4_upper_rate=Decimal("0.02"),
        psa_basic_pence=100000,
        psa_higher_pence=50000,
        starting_savings_limit_pence=500000,
        dividend_allowance_pence=50000,
        dividend_rates=(Decimal("0.0875"), Decimal("0.3375"), Decimal("0.3935")),
        ct_small_profits_rate=Decimal("0.19"),
        ct_main_rate=Decimal("0.25"),
        ct_lower_limit_pence=5000000,
        ct_upper_limit_pence=25000000,
        ct_marginal_fraction=Decimal("0.015"),
        cgt_exempt_pence=300000,
        cgt_basic_rate=Decimal("0.18"),
        cgt_higher_rate=Decimal("0.24"),
        mtd_gross_threshold_pence=0,
        student_loans=_BASE_STUDENT_LOANS_2026,
    ),
    "2025-26": TaxYearRuleSet(
        tax_year="2025-26",
        label="2025/26",
        start_date="2025-04-06",
        end_date="2026-04-05",
        version_tag="2025-26.1",
        personal_allowance_pence=1257000,
        pa_taper_threshold_pence=10000000,
        marriage_allowance_transfer_pence=126000,
        marriage_allowance_max_saving_pence=25200,
        trading_allowance_pence=100000,
        property_allowance_pence=100000,
        ewni_basic_width_pence=3770000,
        ewni_higher_limit_pence=12514000,
        ewni_rates=(Decimal("0.20"), Decimal("0.40"), Decimal("0.45")),
        scotland_bands=_SCOTLAND_BANDS_2026,
        nic4_lower_limit_pence=1257000,
        nic4_upper_limit_pence=5027000,
        nic4_main_rate=Decimal("0.06"),
        nic4_upper_rate=Decimal("0.02"),
        psa_basic_pence=100000,
        psa_higher_pence=50000,
        starting_savings_limit_pence=500000,
        dividend_allowance_pence=50000,
        dividend_rates=(Decimal("0.0875"), Decimal("0.3375"), Decimal("0.3935")),
        ct_small_profits_rate=Decimal("0.19"),
        ct_main_rate=Decimal("0.25"),
        ct_lower_limit_pence=5000000,
        ct_upper_limit_pence=25000000,
        ct_marginal_fraction=Decimal("0.015"),
        cgt_exempt_pence=300000,
        cgt_basic_rate=Decimal("0.18"),
        cgt_higher_rate=Decimal("0.24"),
        mtd_gross_threshold_pence=0,
        student_loans=_BASE_STUDENT_LOANS_2026,
    ),
    "2026-27": TaxYearRuleSet(
        tax_year="2026-27",
        label="2026/27",
        start_date="2026-04-06",
        end_date="2027-04-05",
        version_tag="2026-27.1",
        personal_allowance_pence=1257000,
        pa_taper_threshold_pence=10000000,
        marriage_allowance_transfer_pence=126000,
        marriage_allowance_max_saving_pence=25200,
        trading_allowance_pence=100000,
        property_allowance_pence=100000,
        ewni_basic_width_pence=3770000,
        ewni_higher_limit_pence=12514000,
        ewni_rates=(Decimal("0.20"), Decimal("0.40"), Decimal("0.45")),
        scotland_bands=_SCOTLAND_BANDS_2026,
        nic4_lower_limit_pence=1257000,
        nic4_upper_limit_pence=5027000,
        nic4_main_rate=Decimal("0.06"),
        nic4_upper_rate=Decimal("0.02"),
        psa_basic_pence=100000,
        psa_higher_pence=50000,
        starting_savings_limit_pence=500000,
        dividend_allowance_pence=50000,
        dividend_rates=(Decimal("0.0875"), Decimal("0.3375"), Decimal("0.3935")),
        ct_small_profits_rate=Decimal("0.19"),
        ct_main_rate=Decimal("0.25"),
        ct_lower_limit_pence=5000000,
        ct_upper_limit_pence=25000000,
        ct_marginal_fraction=Decimal("0.015"),
        cgt_exempt_pence=300000,
        cgt_basic_rate=Decimal("0.18"),
        cgt_higher_rate=Decimal("0.24"),
        mtd_gross_threshold_pence=5000000,
        student_loans=_BASE_STUDENT_LOANS_2026,
    ),
    "2027-28": TaxYearRuleSet(
        tax_year="2027-28",
        label="2027/28",
        start_date="2027-04-06",
        end_date="2028-04-05",
        version_tag="2027-28.1",
        personal_allowance_pence=1257000,
        pa_taper_threshold_pence=10000000,
        marriage_allowance_transfer_pence=126000,
        marriage_allowance_max_saving_pence=25200,
        trading_allowance_pence=100000,
        property_allowance_pence=100000,
        ewni_basic_width_pence=3770000,
        ewni_higher_limit_pence=12514000,
        ewni_rates=(Decimal("0.20"), Decimal("0.40"), Decimal("0.45")),
        scotland_bands=_SCOTLAND_BANDS_2026,
        nic4_lower_limit_pence=1257000,
        nic4_upper_limit_pence=5027000,
        nic4_main_rate=Decimal("0.06"),
        nic4_upper_rate=Decimal("0.02"),
        psa_basic_pence=100000,
        psa_higher_pence=50000,
        starting_savings_limit_pence=500000,
        dividend_allowance_pence=50000,
        dividend_rates=(Decimal("0.0875"), Decimal("0.3375"), Decimal("0.3935")),
        ct_small_profits_rate=Decimal("0.19"),
        ct_main_rate=Decimal("0.25"),
        ct_lower_limit_pence=5000000,
        ct_upper_limit_pence=25000000,
        ct_marginal_fraction=Decimal("0.015"),
        cgt_exempt_pence=300000,
        cgt_basic_rate=Decimal("0.18"),
        cgt_higher_rate=Decimal("0.24"),
        mtd_gross_threshold_pence=3000000,
        student_loans=_BASE_STUDENT_LOANS_2026,
    ),
}


def get_rule_set(tax_year: str = "2026-27") -> TaxYearRuleSet:
    if tax_year not in RULE_SETS:
        raise ValueError(f"Unsupported tax year: {tax_year}")
    return RULE_SETS[tax_year]
