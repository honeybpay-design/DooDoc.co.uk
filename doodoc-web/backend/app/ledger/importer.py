"""Reads a bank-statement CSV into ledger rows. Pure: no database, no network.

Banks export different columns, so we accept the common shapes rather than one fixed layout:
  date + description + one signed amount column (negative = money out)
  date + description + separate money-in and money-out columns
Dates are UK style (day first) or ISO. Anything we cannot read is reported by line number and skipped, never guessed.
"""
import csv
import hashlib
import io
import re
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

MAX_ROWS = 5000

DATE_COLS = ("date", "transaction date", "posting date", "booking date", "value date")
DESC_COLS = ("description", "details", "transaction description", "narrative", "memo", "reference", "payee", "name")
AMOUNT_COLS = ("amount", "value", "transaction amount")
IN_COLS = ("money in", "paid in", "credit", "credit amount", "in", "deposits")
OUT_COLS = ("money out", "paid out", "debit", "debit amount", "out", "withdrawals")
CATEGORY_COLS = ("category",)
DATE_FORMATS = ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d/%m/%y", "%d %b %Y", "%d %B %Y", "%d.%m.%Y")

# First match wins. Suggestions only: the member can change any category afterwards.
KEYWORDS: list[tuple[str, tuple[str, ...]]] = [
    ("Tax & HMRC", ("hmrc", "self assessment", "ct payment")),
    ("Travel", ("trainline", "tfl", "uber", "bolt", "railway", "national rail", "shell", "bp ", "esso", "parking", "ryanair", "easyjet", "airways")),
    ("Software & subscriptions", ("adobe", "microsoft", "google", "github", "notion", "dropbox", "zoom", "slack", "canva", "openai", "anthropic", "subscription", "xero", "quickbooks")),
    ("Phone & internet", ("vodafone", "o2", "ee ", "three", "bt ", "virgin media", "sky broadband", "giffgaff", "broadband")),
    ("Insurance", ("insurance", "aviva", "hiscox", "axa")),
    ("Bank charges", ("bank charge", "account fee", "monthly fee", "interest charged", "overdraft")),
    ("Marketing", ("facebook ads", "meta ads", "google ads", "mailchimp", "vistaprint", "advertising")),
    ("Office & equipment", ("staples", "currys", "apple store", "amazon", "ikea", "screwfix")),
    ("Food & drink", ("tesco", "sainsbury", "asda", "morrisons", "aldi", "lidl", "waitrose", "pret", "costa", "starbucks", "greggs", "mcdonald", "deliveroo", "just eat")),
    ("Home & bills", ("rent", "mortgage", "british gas", "octopus", "edf", "council tax", "thames water", "bulb")),
]


@dataclass(frozen=True)
class ParsedRow:
    occurred_on: str
    kind: str
    amount_pence: int
    description: str
    category: str | None
    source_hash: str


@dataclass(frozen=True)
class Parsed:
    rows: list[ParsedRow]
    skipped: list[str]          # "Line 7: could not read the date", at most 20 of them
    skipped_count: int


class CsvProblem(ValueError):
    """The file as a whole cannot be used (wrong shape, too big). The message is safe to show."""


def guess_category(description: str, kind: str) -> str | None:
    if kind == "income":
        return "Sales"
    text = f" {description.lower()} "
    for category, words in KEYWORDS:
        if any(w in text for w in words):
            return category
    return None


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[\x00-\x1f\x7f]", " ", text)).strip()[:500]


def _date(text: str) -> date | None:
    text = text.strip()
    for fmt in DATE_FORMATS:
        try:
            d = datetime.strptime(text, fmt).date()
        except ValueError:
            continue
        return d if 2000 <= d.year <= 2100 else None
    return None


def _pence(text: str) -> int | None:
    """'£1,234.50', '(12.00)', '-5', '5.00 CR' -> pence (negative for money out). Empty or unreadable -> None."""
    t = text.strip().replace("£", "").replace(",", "").replace(" ", "")
    if not t:
        return None
    negative = t.startswith("(") and t.endswith(")") or t.startswith("-") or t.upper().endswith("DR")
    t = re.sub(r"[()\-+]|CR$|DR$", "", t, flags=re.I)
    try:
        value = Decimal(t)
    except InvalidOperation:
        return None
    if not value.is_finite() or abs(value) >= Decimal("1000000000"):
        return None
    pence = int((abs(value) * 100).to_integral_value())
    return -pence if negative else pence


def _find(header: list[str], names: tuple[str, ...]) -> int | None:
    for name in names:
        if name in header:
            return header.index(name)
    return None


def _delimiter(first_line: str) -> str:
    return max(",;\t", key=first_line.count)


def parse(text: str) -> Parsed:
    text = text.lstrip("\ufeff")
    lines = text.splitlines()
    if not lines or not lines[0].strip():
        raise CsvProblem("The file is empty.")
    reader = csv.reader(io.StringIO(text), delimiter=_delimiter(lines[0]))
    header = [h.strip().lower() for h in next(reader)]
    d_i, t_i = _find(header, DATE_COLS), _find(header, DESC_COLS)
    a_i, in_i, out_i, c_i = _find(header, AMOUNT_COLS), _find(header, IN_COLS), _find(header, OUT_COLS), _find(header, CATEGORY_COLS)
    if d_i is None or (a_i is None and in_i is None and out_i is None):
        raise CsvProblem("We could not find the columns we need. The first row should name a Date column and either an Amount column "
                         "or Money in and Money out columns.")

    rows: list[ParsedRow] = []
    skipped: list[str] = []
    skipped_count = 0
    seen: dict[tuple, int] = {}

    def skip(line: int, why: str) -> None:
        nonlocal skipped_count
        skipped_count += 1
        if len(skipped) < 20:
            skipped.append(f"Line {line}: {why}")

    for line_no, cells in enumerate(reader, start=2):
        if not any(c.strip() for c in cells):
            continue
        if len(rows) + skipped_count >= MAX_ROWS:
            raise CsvProblem(f"That file has more than {MAX_ROWS} rows. Please import it in smaller parts.")
        get = lambda i: cells[i] if i is not None and i < len(cells) else ""   # noqa: E731
        when = _date(get(d_i))
        if when is None:
            skip(line_no, "could not read the date (use day/month/year or year-month-day)")
            continue
        if a_i is not None:
            signed = _pence(get(a_i))
        else:
            money_in, money_out = _pence(get(in_i)) or 0, _pence(get(out_i)) or 0
            signed = abs(money_in) - abs(money_out) if (money_in or money_out) else None
        if signed is None:
            skip(line_no, "could not read the amount")
            continue
        if signed == 0:
            continue
        kind = "income" if signed > 0 else "expense"
        description = _clean(get(t_i))
        category = _clean(get(c_i))[:100] or guess_category(description, kind)
        key = (when.isoformat(), signed, description.lower())
        seen[key] = seen.get(key, 0) + 1   # two identical rows in one file are two payments; re-importing the file adds nothing
        digest = hashlib.sha256(f"{key[0]}|{signed}|{key[2]}|{seen[key]}".encode()).hexdigest()
        rows.append(ParsedRow(when.isoformat(), kind, abs(signed), description, category, digest))
    return Parsed(rows, skipped, skipped_count)
