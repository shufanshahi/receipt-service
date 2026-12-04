from app import db

REQUEST = {
    "donor_name": "Void Donor", "donation_date": "2026-11-25", "payment_method": "cash",
    "lines": [{"purpose": "Fund", "amount": 100, "quantity": 1}],
}


def create(client):
    return client.post("/receipts", json=REQUEST).json()["receipt_no"]


def test_void_keeps_the_record_and_number(client):
    number = create(client)
    response = client.post(f"/receipts/{number}/void", json={"reason": "entered twice"})
    assert response.status_code == 200
    body = response.json()
    assert (body["receipt_no"], body["status"], body["void_reason"]) == (number, "void", "entered twice")
    assert body["voided_at"]
    assert create(client) == "YASS-R-2"  # the voided number is not reused


def test_voiding_twice_is_409_and_keeps_the_first_reason(client):
    number = create(client)
    client.post(f"/receipts/{number}/void", json={"reason": "first"})
    assert client.post(f"/receipts/{number}/void", json={"reason": "second"}).status_code == 409
    assert db.find_receipts(number)[0]["void_reason"] == "first"


def test_unknown_receipt_is_404(client):
    assert client.post("/receipts/YASS-R-99/void", json={"reason": "x"}).status_code == 404


def test_reason_is_required(client):
    number = create(client)
    for body in ({}, {"reason": "   "}):
        assert client.post(f"/receipts/{number}/void", json=body).status_code == 422
    assert db.find_receipts(number)[0]["status"] == "active"


def test_a_number_shared_by_several_records_is_409(client):
    # Legacy data: no unique index, same number twice
    with db.transaction() as conn:
        conn.execute("DROP INDEX ux_receipt_no")
    for donor in ("A", "B"):
        db.save_receipt("YASS-R-1000", donor, "CASH", 1, None)
    assert client.post("/receipts/YASS-R-1000/void", json={"reason": "x"}).status_code == 409
    assert {r["status"] for r in db.list_receipts()} == {"active"}
