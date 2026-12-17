from __future__ import annotations

from collections.abc import Sequence
from typing import Any, Generic, TypeVar

from sqlalchemy import func, select
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from app.db.base import Base

ModelT = TypeVar("ModelT", bound=Base)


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
        statement = sqlite_insert(self.model.__table__).values(list(rows))
        statement = statement.on_conflict_do_nothing(index_elements=list(conflict_columns))
        result = self.session.execute(statement)
        self.session.flush()
        return int(result.rowcount or 0)
