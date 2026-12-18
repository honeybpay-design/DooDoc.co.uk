from dataclasses import dataclass
from decimal import Decimal as D


@dataclass(frozen=True)
class RuleSet:
    version: str
    tax_year: str
    status: str  # 'approved' only after tax-professional sign-off
    source_checked: str
    personal_allowance: D
    taper_threshold: D  # adjusted net income above which the allowance reduces by 1 per 2
    basic_rate: D
    basic_band_top: D  # width of basic band, measured on taxable income
    higher_rate: D
    higher_band_top: D  # taxable income above this is taxed at the additional rate
    additional_rate: D
    class4_lower: D
    class4_upper: D
    class4_main: D
    class4_upper_rate: D


# England, Wales and Northern Ireland only (Scottish rates differ).
# Figures checked against www.gov.uk/income-tax-rates and
# www.gov.uk/self-employed-national-insurance-rates on 2026-12-18. Class 2 is not payable on
# these profits (small profits threshold 7,105), so it is not computed.
RULES = {'2026/27': RuleSet(
    '2026-27.2', '2026/27', 'pending', '2026-12-18',
    D('12570'), D('100000'), D('0.20'), D('37700'), D('0.40'), D('125140'), D('0.45'),
    D('12570'), D('50270'), D('0.06'), D('0.02'))}


def get_rules(year: str, allow_pending: bool = False) -> RuleSet:
    if year not in RULES:
        raise KeyError(f'No rules for tax year {year}')
    r = RULES[year]
    if r.status != 'approved' and not allow_pending:
        raise PermissionError('Tax rule set not approved by a tax professional')
    return r
