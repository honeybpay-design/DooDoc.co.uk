from dataclasses import dataclass
from decimal import Decimal
@dataclass(frozen=True)
class RuleSet:
    version: str; tax_year: str; status: str
    personal_allowance: Decimal; basic_rate: Decimal; basic_band_top: Decimal
    class4_lower: Decimal; class4_upper: Decimal; class4_main: Decimal
RULES = {'2026/27': RuleSet('2026-27.1','2026/27','pending',Decimal('12570'),Decimal('0.20'),
    Decimal('37700'),Decimal('12570'),Decimal('50270'),Decimal('0.06'))}
def get_rules(year: str, allow_pending: bool=False) -> RuleSet:
    r = RULES[year]
    if r.status != 'approved' and not allow_pending:
        raise PermissionError('Tax rule set not approved by a tax professional')
    return r
