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


def save_receipt(receipt_no, donor_name, payment_method, total, file_path, db_path=None, conn=None):
    """Insert a receipt. With conn, the caller's transaction() does the commit."""
    values = (receipt_no, donor_name, payment_method, total, file_path, datetime.now().isoformat())
    sql = (
        "INSERT INTO receipts (receipt_no, donor_name, payment_method, total, file_path, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?)"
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


def get_receipt(receipt_no, db_path=None):
    conn = get_connection(db_path)
    row = conn.execute("SELECT * FROM receipts WHERE receipt_no = ?", (receipt_no,)).fetchone()
    conn.close()
    return dict(row) if row else None
