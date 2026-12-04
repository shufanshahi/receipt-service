import shutil
import sqlite3
from pathlib import Path

import pytest

from app import db

LEGACY = Path(__file__).resolve().parent.parent / "sample_data" / "legacy_receipts.db"
OLD_COLUMNS = "id, receipt_no, donor_name, payment_method, total, file_path, created_at"


@pytest.fixture
def legacy(tmp_path):
    copy = tmp_path / "receipts.db"
    shutil.copy(LEGACY, copy)
    return copy


def old_data(path):
    conn = sqlite3.connect(path)
    rows = conn.execute(f"SELECT {OLD_COLUMNS} FROM receipts ORDER BY id").fetchall()
    conn.close()
    return rows


def test_legacy_database_is_upgraded_without_losing_data(legacy):
    before = old_data(legacy)
    db.init_db(legacy)
    db.init_db(legacy)  # a second start changes nothing
    assert old_data(legacy) == before
    assert len(before) == 7
    assert {r["status"] for r in db.list_receipts(legacy)} == {"active"}
    assert len(list(legacy.parent.glob("receipts.db.bak-*"))) == 1
    assert db.next_receipt_number(legacy) == "YASS-R-1001"


def test_new_database_rejects_a_repeated_number(tmp_path):
    path = tmp_path / "new.db"
    db.init_db(path)
    db.save_receipt("YASS-R-1", "A", "CASH", 1, None, db_path=path)
    with pytest.raises(sqlite3.IntegrityError):
        db.save_receipt("YASS-R-1", "B", "CASH", 1, None, db_path=path)
