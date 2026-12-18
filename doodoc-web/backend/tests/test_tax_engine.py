import pytest
from decimal import Decimal
from app.tax_engine.sole_trader import calculate
from app.tax_engine.rules import get_rules
def test_golden_blueprint_example():
    o = calculate(40000, 10000)
    assert o['taxable_income'] == Decimal('17430')
    assert o['income_tax'] == Decimal('3486.00')
    assert o['class4_ni'] == Decimal('1045.80')
    assert o['total'] == Decimal('4531.80')
def test_below_allowance_is_zero():
    assert calculate(10000, 0)['total'] == 0
def test_expenses_exceed_revenue():
    assert calculate(100, 500)['profit'] == 0
def test_pending_rules_blocked_in_production():
    with pytest.raises(PermissionError): get_rules('2026/27')
@pytest.mark.parametrize('profit,income_tax,class4,total', [
    (60000, '11432.00', '2456.60', '13888.60'),     # higher rate
    (100000, '27432.00', '3256.60', '30688.60'),    # taper starts
    (110000, '33432.00', '3456.60', '36888.60'),    # allowance partly withdrawn (7,570)
    (130000, '44703.00', '3856.60', '48559.60'),    # allowance nil, additional rate
])
def test_higher_bands_and_taper_hand_computed(profit, income_tax, class4, total):
    o = calculate(profit, 0)
    assert (o['income_tax'], o['class4_ni'], o['total']) == (Decimal(income_tax), Decimal(class4), Decimal(total))


def test_monthly_set_aside_and_exclusions_exposed():
    o = calculate(40000, 10000)
    assert o['monthly_set_aside'] == Decimal('377.65') and o['exclusions'] and o['assumptions']


def test_unknown_tax_year_rejected():
    with pytest.raises(KeyError): calculate(1, 0, '2030/31')
