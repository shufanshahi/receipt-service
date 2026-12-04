"""Builds the receipt context and renders the Word receipt."""

from pathlib import Path

from docxtpl import DocxTemplate

from app.thanks import FALLBACK
from app.utils import (
    amount_in_words,
    apply_discount,
    calculate_subtotal,
    format_money,
    line_total,
    parse_date,
)

BASE_DIR = Path(__file__).resolve().parent.parent
TEMPLATE_PATH = BASE_DIR / "templates" / "receipt_template.docx"
OUTPUT_DIR = BASE_DIR / "output"

def build_context(data, receipt_no):
    lines = []
    for l in data["lines"]:
        lines.append({
            "purpose": l["purpose"],
            "quantity": l["quantity"],
            "unit_amount": format_money(l["amount"]),
            "line_total": format_money(line_total(l)),
        })
    subtotal = calculate_subtotal(data["lines"])
    payable = apply_discount(subtotal, data.get("discount_percent"))
    return {
        "receipt_no": receipt_no,
        "donor_name": data["donor_name"].strip(),
        "email": data.get("email") or "",
        "tax_certificate_no": (data.get("tax_certificate_no") or "").strip(),
        "donation_date": parse_date(data["donation_date"]),
        "payment_method": data["payment_method"].upper(),
        "notes": (data.get("notes") or "").strip(),
        "lines": lines,
        "thank_you_note": data.get("thank_you_note") or FALLBACK,
        "subtotal": format_money(subtotal),
        # 10.0 -> "10", 7.5 -> "7.5"; None keeps the Discount line out of the receipt
        "discount_percent": f"{data['discount_percent']:g}" if data.get("discount_percent") else None,
        "payable": payable,
        "payable_display": format_money(payable),
        "payable_words": amount_in_words(payable),
    }


def render_receipt(ctx):
    OUTPUT_DIR.mkdir(exist_ok=True)
    doc = DocxTemplate(str(TEMPLATE_PATH))
    doc.render(ctx, autoescape=True)  # donor text must not be read as Word XML
    out = OUTPUT_DIR / f"{ctx['receipt_no']}.docx"
    doc.save(str(out))
    return out
