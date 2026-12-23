from __future__ import annotations

import sqlite3

import pytest
from sqlalchemy.exc import IntegrityError

from app.models.health_sample import HealthSample
from app.repositories import HealthSampleRepository
from tests.factories import make_batch, make_sample, sample_fields
from tests.helpers import hash_for


def test_bulk_insert_ignores_duplicate_source_hash(session) -> None:
    batch_id = make_batch(session)
    repo = HealthSampleRepository(session)
    rows = [sample_fields(batch_id, label="dup-1"), sample_fields(batch_id, label="dup-2")]
    assert repo.bulk_insert_ignore_conflicts(rows) == 2
    assert repo.bulk_insert_ignore_conflicts(rows) == 0
    assert repo.count_for_batch(batch_id) == 2
    assert repo.get_by_source_hash(hash_for("dup-1")) is not None


def test_orm_unique_source_hash_constraint(session) -> None:
    batch_id = make_batch(session)
    repo = HealthSampleRepository(session)
    repo.add(make_sample(batch_id, label="unique-1"))
    session.commit()

    duplicate = make_sample(batch_id, label="unique-1")
    session.add(duplicate)
    with pytest.raises(IntegrityError):
        session.commit()
    session.rollback()
    assert repo.count() == 1


def test_bulk_insert_chunks_under_windows_sqlite_variable_limit(session) -> None:
    """A 120-row insert has 19 columns per row; with the official Windows
    SQLite limit (999 here to reproduce it cheaply) one statement would use
    2280 bound parameters and fail with "too many SQL variables"."""

    batch_id = make_batch(session)
    repo = HealthSampleRepository(session)
    dbapi = session.connection().connection.dbapi_connection
    previous = dbapi.getlimit(sqlite3.SQLITE_LIMIT_VARIABLE_NUMBER)
    dbapi.setlimit(sqlite3.SQLITE_LIMIT_VARIABLE_NUMBER, 999)
    try:
        rows = [sample_fields(batch_id, label=f"limit-{i}") for i in range(120)]
        assert repo.bulk_insert_ignore_conflicts(rows) == 120
        assert repo.count_for_batch(batch_id) == 120
        assert repo.bulk_insert_ignore_conflicts(rows) == 0
        assert repo.count_for_batch(batch_id) == 120
    finally:
        dbapi.setlimit(sqlite3.SQLITE_LIMIT_VARIABLE_NUMBER, previous)
