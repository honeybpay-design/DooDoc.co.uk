"""Monthly summary arithmetic and alerts (pure), and the bank CSV reader."""
from datetime import date
from types import SimpleNamespace as R

import pytest

from app.ledger import importer, insights


def row(on, kind, pounds, category=None, description=""):
    return R(occurred_on=on, kind=kind, amount_pence=int(round(pounds * 100)), category=category, description=description)


JUNE = [row("2026-06-05", "income", 2000, "Sales"), row("2026-06-10", "expense", 100, "Travel"), row("2026-06-20", "expense", 300, "Software & subscriptions")]


def test_rise_is_reported_with_the_categories_that_caused_it():
    rows = JUNE + [row("2026-07-03", "income", 2000), row("2026-07-04", "expense", 420, "Travel", "Trainline"), row("2026-07-08", "expense", 310, "Software & subscriptions")]
    s = insights.build(rows, "2026-07", date(2026, 8, 2))
    assert (s["income"], s["expenses"], s["net"]) == ("2000.00", "730.00", "1270.00")
    assert s["previous"]["expenses"] == "400.00" and s["expense_change_percent"] == 82
    warn = [a["text"] for a in s["alerts"] if a["level"] == "warn"]
    assert warn and "£330.00 more than last month" in warn[0] and "Travel (+£320.00)" in warn[0]
    travel = next(c for c in s["categories"] if c["category"] == "Travel")
    assert (travel["this_month"], travel["last_month"], travel["change"], travel["change_percent"]) == ("420.00", "100.00", "320.00", 320)
    assert s["top_expenses"][0]["description"] == "Trainline"


def test_running_month_is_compared_with_the_same_days_of_last_month():
    # Today is 12 July. Last month had £100 by the 12th and £300 more on the 20th: only the first counts.
    rows = JUNE + [row("2026-07-02", "expense", 105, "Travel")]
    s = insights.build(rows, "2026-07", date(2026, 7, 12))
    assert s["partial"] and s["compared_through_day"] == 12 and s["compared_with"] == "the same days of last month"
    assert s["previous"]["expenses"] == "100.00"
    assert not any(a["text"].startswith("You have spent") and "more than the same days" in a["text"] for a in s["alerts"])   # £105 against £100 is no reason to warn
    assert any("Money coming in is" in a["text"] for a in s["alerts"])   # but last month's pay had landed by the 12th and this month's has not


def test_small_changes_do_not_raise_a_warning():
    rows = [row("2026-06-05", "expense", 1000, "Travel"), row("2026-07-05", "expense", 1030, "Travel"), row("2026-06-06", "income", 5000), row("2026-07-06", "income", 5000)]
    assert insights.build(rows, "2026-07", date(2026, 8, 1))["alerts"] == []


def test_fall_in_spending_is_information_not_a_warning():
    rows = [row("2026-06-05", "expense", 800, "Travel"), row("2026-07-05", "expense", 200, "Travel"), row("2026-06-06", "income", 5000), row("2026-07-06", "income", 5000)]
    a = insights.build(rows, "2026-07", date(2026, 8, 1))["alerts"]
    assert [x["level"] for x in a] == ["info"] and "£600.00 less" in a[0]["text"]


def test_spending_more_than_earning_and_income_drop():
    rows = [row("2026-06-05", "income", 3000), row("2026-07-05", "income", 1000), row("2026-07-06", "expense", 1500, "Other")]
    texts = [a["text"] for a in insights.build(rows, "2026-07", date(2026, 8, 1))["alerts"]]
    assert any("Money coming in is £2,000.00 lower" in t for t in texts)
    assert any("£500.00 more than you have brought in" in t for t in texts)


def test_empty_and_first_month_are_explained_not_alarming():
    assert "Nothing recorded for this month" in insights.build([], "2026-07", date(2026, 8, 1))["alerts"][0]["text"]
    only_now = insights.build([row("2026-07-05", "expense", 90)], "2026-07", date(2026, 8, 1))
    assert "nothing to compare" in only_now["alerts"][0]["text"]


def test_transfers_are_ignored_and_uncategorised_is_flagged():
    rows = [row("2026-07-05", "transfer", 9999), row("2026-07-06", "expense", 200), row("2026-06-06", "expense", 200), row("2026-07-07", "income", 900)]
    s = insights.build(rows, "2026-07", date(2026, 8, 1))
    assert s["expenses"] == "200.00" and s["income"] == "900.00"
    assert any("no category yet" in a["text"] for a in s["alerts"])


def test_january_looks_back_to_december_and_future_months_are_refused():
    s = insights.build([row("2025-12-10", "expense", 100)], "2026-01", date(2026, 1, 31))
    assert s["previous_month"] == "2025-12" and s["previous"]["expenses"] == "100.00"
    with pytest.raises(ValueError):
        insights.build([], "2026-02", date(2026, 1, 31))
    for bad in ("2026-13", "26-01", "2026-1", "x"):
        with pytest.raises(ValueError):
            insights.parse_month(bad)


def test_trend_has_six_months_oldest_first():
    t = insights.build([], "2026-03", date(2026, 8, 1))["trend"]
    assert [x["month"] for x in t] == ["2025-10", "2025-11", "2025-12", "2026-01", "2026-02", "2026-03"]


# ---------------------------------------------------------------- CSV reader

def test_signed_amount_csv_uk_dates_and_categories():
    p = importer.parse("Date,Description,Amount\n01/07/2026,TRAINLINE LONDON,-£42.10\n02/07/2026,Client payment,\"1,200.00\"\n03/07/2026,Adobe,(9.99)\n")
    assert [(r.occurred_on, r.kind, r.amount_pence, r.category) for r in p.rows] == [
        ("2026-07-01", "expense", 4210, "Travel"), ("2026-07-02", "income", 120000, "Sales"), ("2026-07-03", "expense", 999, "Software & subscriptions")]


def test_in_out_columns_semicolons_and_bom():
    p = importer.parse("\ufeffDate;Details;Paid in;Paid out\n2026-07-01;Sale;100,50;\n2026-07-02;Lunch;;4.00\n".replace("100,50", "100.50"))
    assert [(r.kind, r.amount_pence) for r in p.rows] == [("income", 10050), ("expense", 400)]


def test_unreadable_lines_are_reported_not_guessed():
    p = importer.parse("Date,Description,Amount\n31/02/2026,x,5\n01/07/2026,y,abc\n01/07/2026,ok,-5\n,,\n")
    assert len(p.rows) == 1 and p.skipped_count == 2
    assert p.skipped[0].startswith("Line 2") and p.skipped[1].startswith("Line 3")


def test_identical_rows_in_one_file_are_kept_but_a_repeat_import_matches_exactly():
    text = "Date,Description,Amount\n01/07/2026,Coffee,-3.00\n01/07/2026,Coffee,-3.00\n"
    a, b = importer.parse(text), importer.parse(text)
    assert len(a.rows) == 2 and a.rows[0].source_hash != a.rows[1].source_hash
    assert [r.source_hash for r in a.rows] == [r.source_hash for r in b.rows]


def test_files_we_cannot_use_are_refused_with_a_reason():
    for bad in ("", "Foo,Bar\n1,2\n"):
        with pytest.raises(importer.CsvProblem):
            importer.parse(bad)


def test_descriptions_lose_control_characters_and_are_capped():
    p = importer.parse("Date,Description,Amount\n01/07/2026,\"a\x00b\nc\",-1\n")
    assert p.rows[0].description == "a b c"
