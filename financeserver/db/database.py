# server/db/database.py
import sqlite3
import threading
import logging
from dataclasses import dataclass, field as dc_field
from config import DB_PATH

logger = logging.getLogger(__name__)
_lock  = threading.Lock()
_conn: sqlite3.Connection | None = None


@dataclass
class InsertResult:
    inserted:   list = dc_field(default_factory=list)
    duplicates: list = dc_field(default_factory=list)
    errors:     list = dc_field(default_factory=list)


def _get_conn() -> sqlite3.Connection:
    global _conn
    if _conn is None:
        _conn = sqlite3.connect(DB_PATH, check_same_thread=False)
        _conn.row_factory = sqlite3.Row
        _conn.execute("PRAGMA journal_mode=WAL")
    return _conn


def init_db() -> None:
    _get_conn().executescript("""
        CREATE TABLE IF NOT EXISTS transactions (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            date         TEXT    NOT NULL,
            description  TEXT    NOT NULL,
            amount_pence INTEGER NOT NULL,
            direction    TEXT    NOT NULL DEFAULT 'expense',
            category     TEXT    NOT NULL DEFAULT 'Uncategorized',
            hash         TEXT    NOT NULL UNIQUE,
            is_duplicate INTEGER NOT NULL DEFAULT 0,
            imported_at  TEXT    NOT NULL,
            source_type  TEXT    NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_date     ON transactions(date);
        CREATE INDEX IF NOT EXISTS idx_category ON transactions(category);
        CREATE INDEX IF NOT EXISTS idx_direction ON transactions(direction);
        CREATE INDEX IF NOT EXISTS idx_hash     ON transactions(hash);
    """)
    try:
        _get_conn().execute("ALTER TABLE transactions ADD COLUMN direction TEXT NOT NULL DEFAULT 'expense'")
    except sqlite3.OperationalError:
        pass
    _get_conn().commit()


def insert_transactions(transactions: list) -> InsertResult:
    result = InsertResult()
    conn   = _get_conn()
    with _lock:
        try:
            conn.execute("BEGIN")
            for tx in transactions:
                exists = conn.execute(
                    "SELECT id FROM transactions WHERE hash = ?", (tx["hash"],)
                ).fetchone()
                if exists:
                    tx["is_duplicate"] = True
                    result.duplicates.append(tx)
                else:
                    try:
                        conn.execute(
                            """INSERT INTO transactions
                               (date,description,amount_pence,direction,category,hash,
                                is_duplicate,imported_at,source_type)
                               VALUES (?,?,?,?,?,?,?,?,?)""",
                            (tx["date"], tx["description"], tx["amount_pence"],
                             tx["direction"], tx["category"], tx["hash"], 0,
                             tx["imported_at"], tx["source_type"]),
                        )
                        result.inserted.append(tx)
                    except sqlite3.IntegrityError:
                        tx["is_duplicate"] = True
                        result.duplicates.append(tx)
            conn.execute("COMMIT")
        except Exception as e:
            conn.execute("ROLLBACK")
            result.errors.append(str(e))
    return result


def get_summary_by_category(start_date=None, end_date=None, direction="expense") -> list:
    q, p = """
        SELECT
            category,
            direction,
            SUM(amount_pence) AS total_pence,
            COUNT(*) AS count
        FROM transactions
        WHERE is_duplicate=0 AND direction=?
    """, [direction]
    if start_date: q += " AND date >= ?"; p.append(start_date)
    if end_date:   q += " AND date <= ?"; p.append(end_date)
    q += " GROUP BY category, direction ORDER BY total_pence DESC"
    return [dict(r) for r in _get_conn().execute(q, p).fetchall()]


def get_summary_by_date(group_by="month", start_date=None, end_date=None) -> list:
    period = "substr(date,1,7)" if group_by == "month" else "date"
    q, p = f"""
        SELECT
            {period} AS period,
            SUM(CASE WHEN direction='expense' THEN amount_pence ELSE 0 END) AS expense_pence,
            SUM(CASE WHEN direction='income' THEN amount_pence ELSE 0 END) AS income_pence,
            SUM(CASE WHEN direction='income' THEN amount_pence ELSE -amount_pence END) AS net_pence,
            SUM(CASE WHEN direction='expense' THEN amount_pence ELSE 0 END) AS total_pence,
            COUNT(*) AS count
        FROM transactions
        WHERE is_duplicate=0
    """, []
    if start_date: q += " AND date >= ?"; p.append(start_date)
    if end_date:   q += " AND date <= ?"; p.append(end_date)
    q += " GROUP BY period ORDER BY period ASC"
    return [dict(r) for r in _get_conn().execute(q, p).fetchall()]


def get_duplicates() -> list:
    return [dict(r) for r in _get_conn().execute(
        "SELECT * FROM transactions WHERE is_duplicate=1 ORDER BY date DESC"
    ).fetchall()]


def dismiss_duplicate(tx_id: int) -> None:
    with _lock:
        _get_conn().execute("UPDATE transactions SET is_duplicate=0 WHERE id=?", (tx_id,))
        _get_conn().commit()


def delete_transaction(tx_id: int) -> None:
    with _lock:
        _get_conn().execute("DELETE FROM transactions WHERE id=?", (tx_id,))
        _get_conn().commit()


