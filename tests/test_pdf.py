from app import db, main

REQUEST = {
    "donor_name": "Pdf Donor", "donation_date": "2026-11-25", "payment_method": "cash",
    "lines": [{"purpose": "Fund", "amount": 100, "quantity": 1}],
}


def test_no_pdf_unless_asked(client, output_dir):
    assert "pdf" not in client.post("/receipts", json=REQUEST).json()
    assert list(output_dir.glob("*.pdf")) == []


def test_requested_pdf_is_returned_and_downloadable(client, monkeypatch):
    def fake_convert(docx_path):
        pdf_path = docx_path.with_suffix(".pdf")
        pdf_path.write_bytes(b"%PDF-1.7")
        return pdf_path

    monkeypatch.setattr(main, "convert_to_pdf", fake_convert)
    body = client.post("/receipts", json=dict(REQUEST, include_pdf=True)).json()
    assert body["pdf"].endswith("YASS-R-1.pdf")
    assert client.get("/files", params={"name": "YASS-R-1.pdf"}).content == b"%PDF-1.7"


def test_failed_conversion_still_issues_the_receipt(client, monkeypatch):
    monkeypatch.setattr(main, "convert_to_pdf", lambda path: None)
    response = client.post("/receipts", json=dict(REQUEST, include_pdf=True))
    assert response.status_code == 200
    assert response.json()["pdf"] is None
    assert len(db.list_receipts()) == 1
