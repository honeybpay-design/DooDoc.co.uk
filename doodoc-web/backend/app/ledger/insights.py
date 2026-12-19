"""Monthly money summary: this month against last month, and what changed. Pure functions over ledger rows (no database),
so the arithmetic is easy to test. All money is integer pence until the last step.

Honesty rules the code keeps:
- A month that is still running is compared with the SAME DAYS of last month, never with a whole month (that would always
  look like a fall in spending early in the month and hide a real rise).
- Only what the member recorded or imported is counted. The text says so; it never claims to know their real balance.
- Transfers are not income or spending and are left out.
"""
from calendar import monthrange
from collections import defaultdict
from datetime import date
from decimal import Decimal
from typing import Protocol

UNCATEGORISED = "Uncategorised"
MIN_RISE_PENCE = 5000     # a change smaller than £50 is not worth a warning
MIN_RISE_PERCENT = 10     # nor is one smaller than 10%
TREND_MONTHS = 6

# Categories the screens offer. The API accepts any text up to 100 characters; these are only the suggestions.
EXPENSE_CATEGORIES = ["Travel", "Software & subscriptions", "Office & equipment", "Marketing", "Professional fees", "Insurance",
                      "Phone & internet", "Stock & materials", "Bank charges", "Food & drink", "Home & bills", "Shopping", "Tax & HMRC", "Other"]
INCOME_CATEGORIES = ["Sales", "Other income"]


class Row(Protocol):
    occurred_on: str
    kind: str
    amount_pence: int
    category: str | None
    description: str | None


def gbp(pence: int) -> str:
    return f"{Decimal(pence) / 100:.2f}"


def _money(pence: int) -> str:
    """For sentences: £1,234.50."""
    return f"£{Decimal(abs(pence)) / 100:,.2f}"


def parse_month(value: str) -> tuple[int, int]:
    try:
        year, month = (int(x) for x in value.split("-"))
        date(year, month, 1)
        if len(value) != 7:
            raise ValueError
    except (ValueError, TypeError):
        raise ValueError("Month must look like 2026-12") from None
    return year, month


def month_before(year: int, month: int) -> tuple[int, int]:
    return (year - 1, 12) if month == 1 else (year, month - 1)


def _in_month(r: Row, year: int, month: int, through_day: int) -> bool:
    prefix = f"{year:04d}-{month:02d}-"
    return r.occurred_on.startswith(prefix) and int(r.occurred_on[8:10]) <= through_day and r.kind in ("income", "expense")


def _totals(rows: list[Row]) -> tuple[int, int]:
    return (sum(r.amount_pence for r in rows if r.kind == "income"), sum(r.amount_pence for r in rows if r.kind == "expense"))


def _by_category(rows: list[Row]) -> dict[str, int]:
    out: dict[str, int] = defaultdict(int)
    for r in rows:
        if r.kind == "expense":
            out[r.category or UNCATEGORISED] += r.amount_pence
    return out


def _pct(now: int, before: int) -> int | None:
    return None if before == 0 else round((now - before) * 100 / before)


def build(rows: list[Row], month: str, today: date) -> dict:
    year, mon = parse_month(month)
    if (year, mon) > (today.year, today.month):
        raise ValueError("That month has not started yet.")
    partial = (year, mon) == (today.year, today.month)
    last_day = monthrange(year, mon)[1]
    through = today.day if partial else last_day
    py, pm = month_before(year, mon)
    prev_through = min(through, monthrange(py, pm)[1])

    now_rows = [r for r in rows if _in_month(r, year, mon, through)]
    prev_rows = [r for r in rows if _in_month(r, py, pm, prev_through)]
    income, spent = _totals(now_rows)
    p_income, p_spent = _totals(prev_rows)
    then = "the same days of last month" if partial else "last month"

    now_cat, prev_cat = _by_category(now_rows), _by_category(prev_rows)
    categories = sorted(({"category": c, "this_month": gbp(now_cat.get(c, 0)), "last_month": gbp(prev_cat.get(c, 0)),
                          "change": gbp(now_cat.get(c, 0) - prev_cat.get(c, 0)), "change_percent": _pct(now_cat.get(c, 0), prev_cat.get(c, 0)),
                          "_now": now_cat.get(c, 0), "_diff": now_cat.get(c, 0) - prev_cat.get(c, 0)}
                         for c in set(now_cat) | set(prev_cat)), key=lambda x: (-x["_now"], x["category"]))
    rises = sorted((c for c in categories if c["_diff"] >= MIN_RISE_PENCE), key=lambda c: -c["_diff"])[:3]
    top = sorted((r for r in now_rows if r.kind == "expense"), key=lambda r: (-r.amount_pence, r.occurred_on))[:3]

    alerts: list[dict] = []
    if not now_rows:
        alerts.append({"level": "info", "text": "Nothing recorded for this month yet. Add what you have earned and spent, or import a bank statement."})
    elif not prev_rows:
        alerts.append({"level": "info", "text": f"Nothing was recorded for {then}, so there is nothing to compare with yet."})
    else:
        diff = spent - p_spent
        rose = diff >= MIN_RISE_PENCE and (p_spent == 0 or diff * 100 >= MIN_RISE_PERCENT * p_spent)
        if rose:
            text = f"You have spent {_money(diff)} more than {then} ({_money(spent)} compared with {_money(p_spent)})."
            if rises:
                text += " Most of the rise: " + ", ".join(f"{c['category']} (+{_money(c['_diff'])})" for c in rises) + "."
            alerts.append({"level": "warn", "text": text})
        elif -diff >= MIN_RISE_PENCE and p_spent and -diff * 100 >= MIN_RISE_PERCENT * p_spent:
            alerts.append({"level": "info", "text": f"You have spent {_money(diff)} less than {then} ({_money(spent)} compared with {_money(p_spent)})."})
        drop = p_income - income
        if drop >= MIN_RISE_PENCE and p_income and drop * 100 >= MIN_RISE_PERCENT * p_income:
            alerts.append({"level": "warn", "text": f"Money coming in is {_money(drop)} lower than {then} ({_money(income)} compared with {_money(p_income)})."})
    if now_rows and spent > income:
        alerts.append({"level": "warn", "text": f"You have spent {_money(spent - income)} more than you have brought in so far this month."})
    uncategorised = now_cat.get(UNCATEGORISED, 0)
    if uncategorised and spent and uncategorised * 100 >= 30 * spent:
        alerts.append({"level": "info", "text": f"{_money(uncategorised)} of your spending has no category yet, so the breakdown is incomplete."})

    trend, y, m = [], year, mon
    for _ in range(TREND_MONTHS):
        end = today.day if (y, m) == (today.year, today.month) else monthrange(y, m)[1]
        i, e = _totals([r for r in rows if _in_month(r, y, m, end)])
        trend.append({"month": f"{y:04d}-{m:02d}", "income": gbp(i), "expenses": gbp(e), "net": gbp(i - e)})
        y, m = month_before(y, m)
    trend.reverse()

    return {
        "month": f"{year:04d}-{mon:02d}", "previous_month": f"{py:04d}-{pm:02d}", "partial": partial,
        "compared_through_day": through if partial else None,
        "compared_with": then,
        "income": gbp(income), "expenses": gbp(spent), "net": gbp(income - spent),
        "previous": {"income": gbp(p_income), "expenses": gbp(p_spent), "net": gbp(p_income - p_spent)},
        "expense_change_percent": _pct(spent, p_spent),
        "categories": [{k: v for k, v in c.items() if not k.startswith("_")} for c in categories],
        "top_expenses": [{"date": r.occurred_on, "description": r.description or "", "category": r.category or UNCATEGORISED,
                          "amount": gbp(r.amount_pence)} for r in top],
        "alerts": alerts, "trend": trend,
        "note": "Based only on the transactions you have added or imported. Transfers are left out. Not tax or financial advice.",
    }
