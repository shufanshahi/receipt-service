import copy
import json
from datetime import date, timedelta
from pathlib import Path

import pytest

from app import db

SAMPLES = Path(__file__).resolve().parent.parent / "sample_data"
VALID = json.loads((SAMPLES / "receipt_basic.json").read_text())


def assert_rejected(client, output_dir, response, field):
    assert response.status_code == 422
    assert field in str(response.json()["detail"])
    assert db.list_receipts() == []
    assert list(output_dir.iterdir()) == []


@pytest.mark.parametrize("field, value", [
    ("donor_name", "   "),
    ("donor_name", "bad\u0000name"),
    ("email", "not-an-email"),
    ("donation_date", "2026-02-30"),
    ("donation_date", "03/12/2026"),
    ("donation_date", (date.today() + timedelta(days=1)).isoformat()),
    ("payment_method", "crypto"),
    ("discount_percent", 80),
    ("discount_percent", -1),
    ("lines", []),
    ("lines", [{"purpose": "x", "amount": -500, "quantity": 1}]),
    ("lines", [{"purpose": "x", "amount": 0, "quantity": 1}]),
    ("lines", [{"purpose": "x", "amount": 5, "quantity": 0}]),
    ("lines", [{"purpose": "  ", "amount": 5, "quantity": 1}]),
])
def test_invalid_field_is_rejected(client, output_dir, field, value):
    data = copy.deepcopy(VALID)
    data[field] = value
    assert_rejected(client, output_dir, client.post("/receipts", json=data), field)


@pytest.mark.parametrize("number", ["NaN", "Infinity", "1e999"])
def test_non_finite_amount_is_422_not_500(client, output_dir, number):
    body = json.dumps(VALID).replace('"amount": 1500', '"amount": ' + number)
    response = client.post("/receipts", content=body, headers={"Content-Type": "application/json"})
    assert_rejected(client, output_dir, response, "amount")


def test_invalid_sample_file_is_rejected(client, output_dir):
    data = json.loads((SAMPLES / "receipt_invalid.json").read_text())
    assert_rejected(client, output_dir, client.post("/receipts", json=data), "donor_name")


@pytest.mark.parametrize("name", ["receipt_basic", "receipt_discount", "receipt_new_fields", "receipt_same_donor_again"])
def test_valid_samples_are_accepted(client, name):
    data = json.loads((SAMPLES / f"{name}.json").read_text())
    assert client.post("/receipts", json=data).status_code == 200


def test_payment_method_is_case_insensitive(client):
    data = dict(VALID, payment_method="bKash", email="")
    assert client.post("/receipts", json=data).status_code == 200
    assert db.list_receipts()[0]["payment_method"] == "BKASH"
