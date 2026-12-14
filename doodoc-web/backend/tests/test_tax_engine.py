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
def test_higher_rate_not_silently_computed():
    with pytest.raises(NotImplementedError): calculate(100000, 0)
