import docx

from app.services import build_context, render_receipt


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
