from decimal import Decimal, ROUND_HALF_UP
def D(v): return Decimal(str(v))
def pence(v: Decimal) -> Decimal: return v.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
