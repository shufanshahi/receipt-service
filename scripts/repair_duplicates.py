"""One-time repair of receipt numbers that are shared by several records.

    python -m scripts.repair_duplicates receipts.db           # report only
    python -m scripts.repair_duplicates receipts.db --apply   # back up, then repair

The earliest record keeps the number. Later records get new unused numbers and
remember the old one in original_receipt_no. No record is deleted.
Stop the service before running with --apply.
"""

import argparse
from pathlib import Path

from app import db
from app.services import OUTPUT_DIR


def plan_repairs(conn):
    """Return (rows that need a new number, numbers that are shared)."""
    shared = [r["receipt_no"] for r in conn.execute(
        "SELECT receipt_no FROM receipts GROUP BY receipt_no HAVING COUNT(*) > 1")]
    last = int(db.next_receipt_number(conn=conn).replace(db.PREFIX, "")) - 1
    changes = []
    for number in shared:
        for row in db.find_receipts(number, conn=conn)[1:]:  # ordered by id; keep the first
            last += 1
            changes.append((row["id"], row["donor_name"], number, f"{db.PREFIX}{last}"))
    return changes, shared


def repair(db_path, apply=False, output_dir=OUTPUT_DIR):
    conn = db.get_connection(db_path)
    changes, shared = plan_repairs(conn)
    conn.close()
    if not apply or not changes:
        return changes

    print("Backup:", db.backup_database(db_path))
    db.init_db(db_path)  # make sure the schema is current
    with db.transaction(db_path) as conn:
        columns = {r["name"] for r in conn.execute("PRAGMA table_info(receipts)")}
        if "original_receipt_no" not in columns:
            conn.execute("ALTER TABLE receipts ADD COLUMN original_receipt_no TEXT")
        changes, shared = plan_repairs(conn)
        for number in shared:
            # The one file was overwritten, so it cannot be trusted for any of these records.
            conn.execute("UPDATE receipts SET file_path = NULL WHERE receipt_no = ?", (number,))
        for row_id, _, old, new in changes:
            conn.execute("UPDATE receipts SET receipt_no = ?, original_receipt_no = ? WHERE id = ?",
                         (new, old, row_id))
    db.init_db(db_path)  # now that numbers are unique, the unique index is created

    for number in shared:  # keep the file for finance, but stop serving it
        path = Path(output_dir) / f"{number}.docx"
        if path.is_file():
            path.rename(path.with_suffix(".docx.unverified"))
    return changes


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("database", type=Path)
    parser.add_argument("--apply", action="store_true", help="change the database (default: report only)")
    args = parser.parse_args()
    if not args.database.is_file():
        parser.error(f"{args.database} does not exist")
    changes = repair(args.database, args.apply)
    for row_id, donor, old, new in changes:
        print(f"id {row_id}  {donor}: {old} -> {new}")
    if not changes:
        print("No duplicate receipt numbers.")
    elif not args.apply:
        print("Nothing changed. Run again with --apply to make these changes.")
    else:
        print("Done. These donors need re-issued receipts.")


if __name__ == "__main__":
    main()
