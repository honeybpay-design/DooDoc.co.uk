from decimal import ROUND_DOWN, Decimal

from .money import D, pence
from .rules import get_rules

ZERO = Decimal(0)


def _slice(amount: Decimal, lower: Decimal, upper: Decimal | None) -> Decimal:
    top = amount if upper is None else min(amount, upper)
    return max(top - lower, ZERO)


def calculate(revenue, expenses, year='2026/27', allow_pending=True) -> dict:
    """Estimate for a sole trader whose only income is trading profit (England, Wales, NI)."""
    r = get_rules(year, allow_pending)
    profit = max(D(revenue) - D(expenses), ZERO)
    loss = pence(max(D(expenses) - D(revenue), ZERO))  # reported only: a loss means no Income Tax or Class 4 NI for the year

    # Personal Allowance: reduced by 1 for every 2 of adjusted net income above the threshold.
    reduction = ((profit - r.taper_threshold) / 2).to_integral_value(ROUND_DOWN) if profit > r.taper_threshold else ZERO
    allowance = max(r.personal_allowance - reduction, ZERO)
    taxable = max(profit - allowance, ZERO)

    basic = _slice(taxable, ZERO, r.basic_band_top)
    higher = _slice(taxable, r.basic_band_top, r.higher_band_top)
    additional = _slice(taxable, r.higher_band_top, None)
    bands = [
        {'band': 'basic', 'rate': str(r.basic_rate), 'taxable': str(basic), 'tax': str(pence(basic * r.basic_rate))},
        {'band': 'higher', 'rate': str(r.higher_rate), 'taxable': str(higher), 'tax': str(pence(higher * r.higher_rate))},
        {'band': 'additional', 'rate': str(r.additional_rate), 'taxable': str(additional), 'tax': str(pence(additional * r.additional_rate))},
    ]
    it = sum((pence(basic * r.basic_rate), pence(higher * r.higher_rate), pence(additional * r.additional_rate)), ZERO)

    c4_main = pence(_slice(profit, r.class4_lower, r.class4_upper) * r.class4_main)
    c4_upper = pence(_slice(profit, r.class4_upper, None) * r.class4_upper_rate)
    c4 = c4_main + c4_upper
    total = it + c4
    return {
        'rule_version': r.version, 'tax_year': r.tax_year, 'status': 'provisional',
        'profit': profit, 'loss': loss, 'personal_allowance': allowance, 'taxable_income': taxable,
        'income_tax': it, 'class4_ni': c4, 'total': total,
        'monthly_set_aside': pence(total / 12), 'effective_rate_percent': pence(total / profit * 100) if profit else ZERO,
        'income_tax_bands': bands,
        'assumptions': ['trading profit is the only income', 'England, Wales or Northern Ireland tax rates (not Scotland)',
                        'standard Personal Allowance, reduced above 100,000', 'Class 2 NI not payable at these profits'],
        'exclusions': ['other income (employment, property, dividends, interest)', 'losses and capital allowances',
                       'student loan, pension and Gift Aid', 'payments on account and tax already paid'],
    }
