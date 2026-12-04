from app import db

REQUEST = {
    "donor_name": "Download Donor", "donation_date": "2026-11-25", "payment_method": "cash",
    "lines": [{"purpose": "Fund", "amount": 100, "quantity": 1}],
}


def test_download_returns_the_receipt(client, output_dir):
    number = client.post("/receipts", json=REQUEST).json()["receipt_no"]
    response = client.get(f"/receipts/{number}/download")
    assert response.status_code == 200
    assert response.content == (output_dir / f"{number}.docx").read_bytes()


def test_unknown_receipt_or_missing_file_is_404(client, output_dir):
    (output_dir / "YASS-R-50.docx").write_bytes(b"no database record")
    assert client.get("/receipts/YASS-R-50/download").status_code == 404
    db.save_receipt("YASS-R-60", "Donor", "CASH", 1, None)
    assert client.get("/receipts/YASS-R-60/download").status_code == 404


def test_shared_number_is_409(client):
    with db.transaction() as conn:
        conn.execute("DROP INDEX ux_receipt_no")
    for donor in ("A", "B"):
        db.save_receipt("YASS-R-1000", donor, "CASH", 1, None)
    assert client.get("/receipts/YASS-R-1000/download").status_code == 409
