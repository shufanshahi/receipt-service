"""SQLite storage for issued receipts."""

import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "receipts.db"
PREFIX = "YASS-R-"


def get_connection(db_path=None):
    conn = sqlite3.connect(db_path or DB_PATH, timeout=30)  # wait for other writers
    conn.row_factory = sqlite3.Row
    return conn


@contextmanager
def transaction(db_path=None):
    """Hold the database write lock; commit on success, roll back on any error."""
    conn = get_connection(db_path)
    try:
        conn.execute("BEGIN IMMEDIATE")
        yield conn
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.close()


# Columns added after the first release. Existing rows get status 'active'.
NEW_COLUMNS = {
    "status": "TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'void'))",
    "void_reason": "TEXT",
    "voided_at": "TEXT",
    "donation_date": "TEXT",
}


def _missing_columns(conn):
    existing = {row["name"] for row in conn.execute("PRAGMA table_info(receipts)")}
    return [name for name in NEW_COLUMNS if name not in existing]


def backup_database(db_path=None):
    """Copy the database next to itself and return the path of the copy."""
    source_path = Path(db_path or DB_PATH)
    target_path = source_path.with_name(f"{source_path.name}.bak-{datetime.now():%Y%m%d-%H%M%S-%f}")
    source = sqlite3.connect(source_path)
    target = sqlite3.connect(target_path)
    source.backup(target)
    target.close()
    source.close()
    return target_path


def migrate(db_path=None):
    """Upgrade an old schema in place. Safe to run on every start."""
    conn = get_connection(db_path)
    needs_backup = bool(_missing_columns(conn)) and conn.execute("SELECT 1 FROM receipts LIMIT 1").fetchone()
    conn.close()
    if needs_backup:
        backup_database(db_path)

    with transaction(db_path) as conn:  # all columns or none
        for name in _missing_columns(conn):
            conn.execute(f"ALTER TABLE receipts ADD COLUMN {name} {NEW_COLUMNS[name]}")
        # Old data may already contain repeated numbers; those must not stop the service.
        duplicate = conn.execute("SELECT 1 FROM receipts GROUP BY receipt_no HAVING COUNT(*) > 1").fetchone()
        if not duplicate:
            conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS ux_receipt_no ON receipts (receipt_no)")


def init_db(db_path=None):
    conn = get_connection(db_path)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS receipts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            receipt_no TEXT NOT NULL,
            donor_name TEXT NOT NULL,
            payment_method TEXT NOT NULL,
            total REAL NOT NULL,
            file_path TEXT,
            created_at TEXT NOT NULL
        )
        """
    )
    conn.commit()
    conn.close()
    migrate(db_path)


def next_receipt_number(db_path=None, conn=None):
    """Return the next receipt number, e.g. YASS-R-1001.

    Pass the connection of an open transaction() so no one else can take the same number.
    """
    own = conn is None
    if own:
        conn = get_connection(db_path)
    # Compare the numeric part: as text, "YASS-R-999" sorts after "YASS-R-1000".
    row = conn.execute(
        "SELECT MAX(CAST(SUBSTR(receipt_no, ?) AS INTEGER)) AS last FROM receipts",
        (len(PREFIX) + 1,),
    ).fetchone()
    if own:
        conn.close()
    return f"{PREFIX}{(row['last'] or 0) + 1}"


def save_receipt(receipt_no, donor_name, payment_method, total, file_path, db_path=None, conn=None,
                 donation_date=None):
    """Insert a receipt. With conn, the caller's transaction() does the commit."""
    values = (receipt_no, donor_name, payment_method, total, file_path, datetime.now().isoformat(), donation_date)
    sql = (
        "INSERT INTO receipts (receipt_no, donor_name, payment_method, total, file_path, created_at, donation_date) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)"
    )
    if conn is not None:
        return conn.execute(sql, values).lastrowid
    with transaction(db_path) as own:
        return own.execute(sql, values).lastrowid


def list_receipts(db_path=None):
    conn = get_connection(db_path)
    rows = conn.execute("SELECT * FROM receipts ORDER BY id DESC").fetchall()
    conn.close()
    return [dict(r) for r in rows]


def find_receipts(receipt_no, db_path=None, conn=None):
    """All records with this number (legacy data can hold more than one)."""
    own = conn is None
    if own:
        conn = get_connection(db_path)
    rows = conn.execute("SELECT * FROM receipts WHERE receipt_no = ? ORDER BY id", (receipt_no,)).fetchall()
    if own:
        conn.close()
    return [dict(r) for r in rows]


def void_receipt(receipt_id, reason, conn):
    """Mark one record void. Returns False if it was not active. The row is never deleted."""
    cur = conn.execute(
        "UPDATE receipts SET status = 'void', void_reason = ?, voided_at = ? WHERE id = ? AND status = 'active'",
        (reason, datetime.now().isoformat(), receipt_id),
    )
    return cur.rowcount == 1


def donation_report(date_from, date_to, db_path=None):
    """Count and total of active receipts per payment method, both dates included."""
    conn = get_connection(db_path)
    rows = conn.execute(
        """
        SELECT payment_method,
               COUNT(*) AS receipt_count,
               ROUND(SUM(total), 2) AS total_amount
        FROM receipts
        WHERE status = 'active'
          -- records from before the migration only have created_at
          AND COALESCE(donation_date, date(created_at)) BETWEEN ? AND ?
        GROUP BY payment_method
        ORDER BY payment_method
        """,
        (date_from, date_to),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]
