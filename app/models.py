import re
from datetime import date
from typing import Annotated, List, Optional

from pydantic import AfterValidator, BaseModel, Field

PAYMENT_METHODS = ("cash", "bkash", "bank")
EMAIL_PATTERN = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")
# Characters that cannot be stored in a Word (XML) document
UNPRINTABLE = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")


def _clean_text(value: str) -> str:
    if UNPRINTABLE.search(value):
        raise ValueError("contains characters that cannot be printed")
    return value.strip()


def _required_text(value: str) -> str:
    value = _clean_text(value)
    if not value:
        raise ValueError("must not be blank")
    return value


def _optional_text(value: Optional[str]) -> Optional[str]:
    """Blank optional fields count as not given."""
    return _clean_text(value) or None if value is not None else None


def _email(value: Optional[str]) -> Optional[str]:
    value = _optional_text(value)
    if value and not EMAIL_PATTERN.fullmatch(value):
        raise ValueError("is not a valid email address")
    return value


def parse_iso_date(value: str) -> date:
    """Accept only a real calendar date written YYYY-MM-DD."""
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise ValueError("must be a date written YYYY-MM-DD")
    return date.fromisoformat(value)  # raises for dates such as 2026-02-30


def _donation_date(value: str) -> str:
    if parse_iso_date(value) > date.today():
        raise ValueError("must not be in the future")
    return value


def _payment_method(value: str) -> str:
    value = value.strip().lower()  # existing clients may send "bKash" or "BANK"
    if value not in PAYMENT_METHODS:
        raise ValueError("must be one of: " + ", ".join(PAYMENT_METHODS))
    return value


RequiredText = Annotated[str, AfterValidator(_required_text)]
OptionalText = Annotated[Optional[str], AfterValidator(_optional_text)]


class Line(BaseModel):
    purpose: RequiredText
    amount: float = Field(ge=0.01, le=1_000_000_000, allow_inf_nan=False)
    quantity: int = Field(1, ge=1, le=10_000)


class VoidRequest(BaseModel):
    reason: RequiredText


class ReceiptRequest(BaseModel):
    donor_name: RequiredText
    email: Annotated[Optional[str], AfterValidator(_email)] = None
    donation_date: Annotated[str, AfterValidator(_donation_date)]  # YYYY-MM-DD
    payment_method: Annotated[str, AfterValidator(_payment_method)]  # cash, bkash or bank
    discount_percent: float = Field(0, ge=0, le=50, allow_inf_nan=False)
    notes: OptionalText = None
    tax_certificate_no: OptionalText = None
    include_pdf: bool = False
    lines: List[Line] = Field(min_length=1)
