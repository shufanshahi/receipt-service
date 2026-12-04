import shutil
from pathlib import Path

from app import db

LEGACY = Path(__file__).resolve().parent.parent / "sample_data" / "legacy_receipts.db"


def report(client, start, end):
    return client.get("/reports/donations", params={"from": start, "to": end})


def add(number, method, total, day):
    db.save_receipt(number, "Donor", method, total, None, donation_date=day)


def test_totals_per_method_exclude_void_and_include_both_ends(client):
    add("YASS-R-1", "CASH", 100.10, "2026-09-01")
    add("YASS-R-2", "CASH", 200.20, "2026-09-30")
    add("YASS-R-3", "CASH", 999, "2026-09-15")
    add("YASS-R-4", "BANK", 50, "2026-10-01")  # outside the range
    client.post("/receipts/YASS-R-3/void", json={"reason": "mistake"})
    body = report(client, "2026-09-01", "2026-09-30").json()
    assert body["payment_methods"] == [{"payment_method": "CASH", "receipt_count": 2, "total_amount": 300.3}]


def test_bad_ranges_are_422(client):
    assert report(client, "2026-10-01", "2026-09-01").status_code == 422
    assert report(client, "2026-02-30", "2026-09-01").status_code == 422
    assert client.get("/reports/donations", params={"from": "2026-09-01"}).status_code == 422


def test_legacy_records_are_reported_by_creation_date(client):
    shutil.copy(LEGACY, db.DB_PATH)
    db.init_db()
    rows = report(client, "2026-09-01", "2026-12-31").json()["payment_methods"]
    assert sum(r["receipt_count"] for r in rows) == 7
    assert sum(r["total_amount"] for r in rows) == 20250.0
