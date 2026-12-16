from __future__ import annotations

from sqlalchemy import text


def test_sqlite_wal_and_foreign_keys_are_enabled(db_engine) -> None:
    with db_engine.connect() as connection:
        assert connection.execute(text("PRAGMA journal_mode")).scalar_one().lower() == "wal"
        assert connection.execute(text("PRAGMA foreign_keys")).scalar_one() == 1
