"""Money, date and wording helpers for donation receipts."""

from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal

ONES = ["", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine"]
TEENS = ["Ten", "Eleven", "Twelve", "Thirteen", "Fourteen", "Fifteen", "Sixteen", "Seventeen", "Eighteen", "Nineteen"]
TENS = ["", "", "Twenty", "Thirty", "Forty", "Fifty", "Sixty", "Seventy", "Eighty", "Ninety"]


CENT = Decimal("0.01")


def to_money(value):
    """Round to 2 decimals, half up. str() keeps 2.675 as typed, not 2.67499999..."""
    return Decimal(str(value)).quantize(CENT, rounding=ROUND_HALF_UP)


def line_total(line):
    """Total for one receipt line (amount x quantity)."""
    return float(to_money(line["amount"]) * line["quantity"])


def calculate_subtotal(lines):
    return float(sum(to_money(line_total(l)) for l in lines))


def apply_discount(subtotal, discount_percent):
    """Return the amount payable after the discount, rounded to 2 decimals."""
    percent = Decimal(str(discount_percent or 0))
    return float(to_money(Decimal(str(subtotal)) * (100 - percent) / 100))


def format_money(amount):
    """1500.5 -> '1,500.50'"""
    return f"{to_money(amount):,.2f}"


def parse_date(date_string):
    """Convert an ISO date 'YYYY-MM-DD' to 'DD/MM/YYYY'."""
    d = datetime.strptime(date_string, "%Y-%m-%d")
    return d.strftime("%d/%m/%Y")


def _below_thousand(n):
    words = []
    if n >= 100:
        words.append(ONES[n // 100] + " Hundred")
        n %= 100
    if n >= 20:
        words.append(TENS[n // 10])
        n %= 10
    elif n >= 10:
        words.append(TEENS[n - 10])
        n = 0
    if n > 0:
        words.append(ONES[n])
    return " ".join(w for w in words if w)


def _integer_in_words(n):
    parts = []
    for size, name in ((1_000_000_000, "Billion"), (1_000_000, "Million"), (1000, "Thousand")):
        if n >= size:
            parts.append(_integer_in_words(n // size) + " " + name)
            n %= size
    if n:
        parts.append(_below_thousand(n))
    return " ".join(parts)


def amount_in_words(amount):
    """1050 -> 'Taka One Thousand Fifty Only'; 12.5 -> 'Taka Twelve and Fifty Paisa Only'."""
    amount = to_money(amount)
    taka = int(amount)
    paisa = int((amount - taka) * 100)
    words = "Taka " + (_integer_in_words(taka) or "Zero")
    if paisa:
        words += " and " + _below_thousand(paisa) + " Paisa"
    return words + " Only"
