from __future__ import annotations

import sqlite3
from collections.abc import Sequence
from typing import Any, Generic, TypeVar

from sqlalchemy import func, select
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from app.db.base import Base

ModelT = TypeVar("ModelT", bound=Base)


def sqlite_insert_chunk_size(
    session: Session,
    rows: Sequence[dict[str, Any]],
    column_count: int | None = None,
) -> int:
    """Rows per multi-row INSERT, bounded by SQLite's variable limit.

    The limit is a compile-time property of the SQLite library: macOS ships
    SQLite with 250000 variables, while the official Windows Python build
    uses 32766.  A 5000-row health sample chunk has 19 columns per row
    (95000 bound parameters) and therefore fails on Windows with
    ``too many SQL variables`` unless the statement is split.
    """

    if not rows:
        return 0
    # Use the table's full column count when supplied: SQLAlchemy also binds
    # Python-side defaults (e.g. created_at), which are not keys in each row.
    columns = column_count or max(len(row) for row in rows)
    if columns <= 0:
        return len(rows)
    try:
        dbapi = session.connection().connection.dbapi_connection
        limit = int(dbapi.getlimit(sqlite3.SQLITE_LIMIT_VARIABLE_NUMBER))
    except (AttributeError, TypeError, ValueError):  # pragma: no cover - old DBAPI fallback
        limit = 999
    return max(1, (limit - 1) // columns)


class BaseRepository(Generic[ModelT]):
    """Small generic CRUD repository; SQL details stay in the repository layer."""

    model: type[ModelT]

    def __init__(self, session: Session) -> None:
        self.session = session

    def add(self, obj: ModelT) -> ModelT:
        self.session.add(obj)
        self.session.flush()
        return obj

    def add_all(self, objects: Sequence[ModelT]) -> list[ModelT]:
        items = list(objects)
        self.session.add_all(items)
        self.session.flush()
        return items

    def get(self, object_id: int) -> ModelT | None:
        return self.session.get(self.model, object_id)

    def list(self, *, limit: int = 100, offset: int = 0) -> list[ModelT]:
        statement = select(self.model).order_by(self.model.id).limit(limit).offset(offset)
        return list(self.session.scalars(statement))

    def count(self) -> int:
        statement = select(func.count()).select_from(self.model)
        return int(self.session.scalar(statement) or 0)

    def update(self, obj: ModelT, **changes: Any) -> ModelT:
        for key, value in changes.items():
            if not hasattr(self.model, key):
                raise AttributeError(f"{self.model.__name__} has no field {key!r}")
            setattr(obj, key, value)
        self.session.flush()
        return obj

    def delete(self, obj: ModelT) -> None:
        self.session.delete(obj)
        self.session.flush()

    def flush(self) -> None:
        self.session.flush()

    def insert_ignore_conflicts(
        self,
        rows: Sequence[dict[str, Any]],
        conflict_columns: Sequence[str],
    ) -> int:
        """SQLite bulk insert; conflicting rows are skipped and not counted.

        SQLite-specific SQL is confined to the repository layer; a future
        PostgreSQL adapter only needs to replace this method's statement.
        """

        if not rows:
            return 0
        chunk_size = sqlite_insert_chunk_size(self.session, rows, len(self.model.__table__.columns))
        total = 0
        for start in range(0, len(rows), chunk_size):
            statement = sqlite_insert(self.model.__table__).values(rows[start : start + chunk_size])
            statement = statement.on_conflict_do_nothing(index_elements=list(conflict_columns))
            result = self.session.execute(statement)
            total += int(result.rowcount or 0)
        self.session.flush()
        return total
