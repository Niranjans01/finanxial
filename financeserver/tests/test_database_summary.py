from db import database


def _reset_db_connection(db_path):
    if database._conn is not None:
        database._conn.close()
    database._conn = None
    database.DB_PATH = str(db_path)


def _close_db_connection():
    if database._conn is not None:
        database._conn.close()
    database._conn = None


def test_category_summary_filters_by_direction(tmp_path, monkeypatch):
    db_path = tmp_path / "finance.db"
    monkeypatch.setattr(database, "DB_PATH", str(db_path))
    _reset_db_connection(db_path)

    try:
        database.init_db()
        database.insert_transactions(
            [
                {
                    "date": "2026-06-01",
                    "description": "Aldi",
                    "amount_pence": 2000,
                    "direction": "expense",
                    "category": "Groceries",
                    "hash": "expense-hash",
                    "imported_at": "2026-06-01T00:00:00+00:00",
                    "source_type": "csv",
                },
                {
                    "date": "2026-06-02",
                    "description": "Employer payroll",
                    "amount_pence": 250000,
                    "direction": "income",
                    "category": "Salary",
                    "hash": "income-hash",
                    "imported_at": "2026-06-02T00:00:00+00:00",
                    "source_type": "csv",
                },
            ]
        )

        expenses = database.get_summary_by_category(direction="expense")
        income = database.get_summary_by_category(direction="income")

        assert expenses == [
            {
                "category": "Groceries",
                "direction": "expense",
                "total_pence": 2000,
                "count": 1,
            }
        ]
        assert income == [
            {
                "category": "Salary",
                "direction": "income",
                "total_pence": 250000,
                "count": 1,
            }
        ]
    finally:
        _close_db_connection()


def test_category_summary_defaults_to_expenses(tmp_path, monkeypatch):
    db_path = tmp_path / "finance.db"
    monkeypatch.setattr(database, "DB_PATH", str(db_path))
    _reset_db_connection(db_path)

    try:
        database.init_db()
        database.insert_transactions(
            [
                {
                    "date": "2026-06-01",
                    "description": "Aldi",
                    "amount_pence": 2000,
                    "direction": "expense",
                    "category": "Groceries",
                    "hash": "default-expense-hash",
                    "imported_at": "2026-06-01T00:00:00+00:00",
                    "source_type": "csv",
                },
                {
                    "date": "2026-06-02",
                    "description": "Employer payroll",
                    "amount_pence": 250000,
                    "direction": "income",
                    "category": "Salary",
                    "hash": "default-income-hash",
                    "imported_at": "2026-06-02T00:00:00+00:00",
                    "source_type": "csv",
                },
            ]
        )

        assert database.get_summary_by_category() == [
            {
                "category": "Groceries",
                "direction": "expense",
                "total_pence": 2000,
                "count": 1,
            }
        ]
    finally:
        _close_db_connection()
