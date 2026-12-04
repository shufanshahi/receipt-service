import docx

from app.services import build_context, render_receipt
from app.utils import amount_in_words


def make_data(**changes):
    data = {
        "donor_name": "Karim", "email": None, "donation_date": "2026-11-25",
        "payment_method": "bank", "discount_percent": 0, "notes": None,
        "lines": [{"purpose": "Fund", "amount": 100, "quantity": 2}],
    }
    data.update(changes)
    return data


def render_text(data):
    """Render a receipt and return (paragraph texts, line-table rows)."""
    document = docx.Document(str(render_receipt(build_context(data, "YASS-R-1"))))
    paragraphs = [p.text for p in document.paragraphs]
    rows = [[cell.text for cell in row.cells] for row in document.tables[0].rows]
    return paragraphs, rows


def test_special_characters_are_printed_literally(output_dir):
    data = make_data(donor_name="A & B <C>", lines=[{"purpose": "<Books> & pens", "amount": 100, "quantity": 2}])
    paragraphs, rows = render_text(data)
    assert "Received with thanks from: A & B <C>" in paragraphs
    assert rows[1] == ["<Books> & pens", "2", "100.00", "200.00"]


def test_printed_line_totals_add_up_to_the_subtotal():
    line = {"purpose": "Fund", "amount": 2.675, "quantity": 2}
    ctx = build_context(make_data(lines=[line, dict(line)]), "YASS-R-1")
    assert [(row["unit_amount"], row["line_total"]) for row in ctx["lines"]] == [("2.68", "5.36")] * 2
    assert ctx["subtotal"] == "10.72"


def test_amount_in_words_for_millions_and_billions():
    assert amount_in_words(1_000_000) == "Taka One Million Only"
    assert amount_in_words(2_015_012) == "Taka Two Million Fifteen Thousand Twelve Only"
    assert amount_in_words(1_000_000_005) == "Taka One Billion Five Only"


def test_amount_in_words_includes_paisa():
    assert amount_in_words(12.5) == "Taka Twelve and Fifty Paisa Only"
    assert amount_in_words(0.05) == "Taka Zero and Five Paisa Only"


def test_discount_percent_is_printed_without_a_trailing_zero(output_dir):
    paragraphs, _ = render_text(make_data(discount_percent=10.0))
    assert "Discount: 10%" in paragraphs
