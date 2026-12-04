import shutil
from pathlib import Path

from app import db
from scripts.repair_duplicates import repair

LEGACY = Path(__file__).resolve().parent.parent / "sample_data" / "legacy_receipts.db"


def test_report_only_changes_nothing(tmp_path):
    path = tmp_path / "receipts.db"
    shutil.copy(LEGACY, path)
    before = path.read_bytes()
    assert len(repair(path, output_dir=tmp_path)) == 3
    assert path.read_bytes() == before


def test_apply_keeps_every_record_and_removes_duplicates(tmp_path):
    path = tmp_path / "receipts.db"
    shutil.copy(LEGACY, path)
    (tmp_path / "YASS-R-1000.docx").write_bytes(b"overwritten document")
    repair(path, apply=True, output_dir=tmp_path)

    rows = sorted(db.list_receipts(path), key=lambda r: r["id"])
    assert len(rows) == 7
    assert [r["receipt_no"] for r in rows[3:]] == [f"YASS-R-{n}" for n in (1000, 1001, 1002, 1003)]
    assert [r["original_receipt_no"] for r in rows[4:]] == ["YASS-R-1000"] * 3
    assert sum(r["total"] for r in rows) == 20250.0
    assert (tmp_path / "YASS-R-1000.docx.unverified").exists()
    assert not (tmp_path / "YASS-R-1000.docx").exists()
    assert repair(path, apply=True, output_dir=tmp_path) == []
