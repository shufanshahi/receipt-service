from concurrent.futures import ThreadPoolExecutor

import pytest

from app import db, main

REQUEST = {
    "donor_name": "Parallel Donor", "donation_date": "2026-11-25", "payment_method": "cash",
    "lines": [{"purpose": "Fund", "amount": 10, "quantity": 1}],
}


def test_concurrent_requests_get_different_numbers(client):
    with ThreadPoolExecutor(max_workers=8) as pool:
        responses = list(pool.map(lambda _: client.post("/receipts", json=REQUEST), range(20)))
    numbers = {r.json()["receipt_no"] for r in responses}
    assert numbers == {f"YASS-R-{n}" for n in range(1, 21)}


def test_failed_save_leaves_no_record_and_no_file(client, output_dir, monkeypatch):
    def fail(*args, **kwargs):
        raise RuntimeError("disk full")

    monkeypatch.setattr(db, "save_receipt", fail)
    with pytest.raises(RuntimeError):
        client.post("/receipts", json=REQUEST)
    assert db.list_receipts() == []
    assert list(output_dir.iterdir()) == []
