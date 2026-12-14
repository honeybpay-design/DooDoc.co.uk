from decimal import Decimal
from .money import D, pence
from .rules import get_rules
def calculate(revenue, expenses, year='2026/27', allow_pending=True) -> dict:
    """Illustrative: trading income only, England, basic-rate band only."""
    r = get_rules(year, allow_pending)
    profit = max(D(revenue) - D(expenses), Decimal(0))
    taxable = max(profit - r.personal_allowance, Decimal(0))
    if taxable > r.basic_band_top: raise NotImplementedError('Higher-rate not supported')
    it = pence(taxable * r.basic_rate)
    c4 = pence(max(min(profit, r.class4_upper) - r.class4_lower, Decimal(0)) * r.class4_main)
    return {'rule_version': r.version, 'status': 'provisional', 'profit': profit,
            'taxable_income': taxable, 'income_tax': it, 'class4_ni': c4, 'total': it + c4,
            'assumptions': ['trading income only','standard personal allowance','England']}
