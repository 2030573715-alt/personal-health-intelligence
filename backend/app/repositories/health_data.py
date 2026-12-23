from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from app.models.activity_summary import ActivitySummary
from app.models.health_sample import HealthSample
from app.models.source_asset import SourceAsset
from app.models.workout import Workout
from app.repositories.base import BaseRepository, sqlite_insert_chunk_size


class HealthSampleRepository(BaseRepository[HealthSample]):
    model = HealthSample

    def get_by_source_hash(self, source_hash: str) -> HealthSample | None:
        statement = select(HealthSample).where(HealthSample.source_hash == source_hash)
        return self.session.scalar(statement)

    def list_by_type(
        self,
        sample_type: str,
        *,
        start_date: date | None = None,
        end_date: date | None = None,
        limit: int = 1000,
        offset: int = 0,
    ) -> list[HealthSample]:
        statement = select(HealthSample).where(HealthSample.sample_type == sample_type)
        if start_date is not None:
            statement = statement.where(HealthSample.local_date >= start_date)
        if end_date is not None:
            statement = statement.where(HealthSample.local_date <= end_date)
        statement = statement.order_by(HealthSample.start_time_utc, HealthSample.id).limit(limit).offset(offset)
        return list(self.session.scalars(statement))

    def count_by_type(self) -> dict[str, int]:
        statement = select(HealthSample.sample_type, func.count()).group_by(HealthSample.sample_type)
        return {sample_type: int(count) for sample_type, count in self.session.execute(statement)}

    def count_for_batch(self, import_batch_id: int) -> int:
        statement = select(func.count()).select_from(HealthSample).where(
            HealthSample.import_batch_id == import_batch_id
        )
        return int(self.session.scalar(statement) or 0)

    def add_many(self, samples: Sequence[HealthSample]) -> list[HealthSample]:
        """ORM batch insert; callers should use a single session transaction."""

        return self.add_all(samples)

    def bulk_insert_ignore_conflicts(self, rows: Sequence[dict[str, Any]]) -> int:
        """SQLite bulk insert skipping duplicate source_hash rows.

        This is intentionally kept inside the repository. The future PostgreSQL
        adapter can use PostgreSQL's ON CONFLICT equivalent at this boundary.
        """

        if not rows:
            return 0
        chunk_size = sqlite_insert_chunk_size(self.session, rows, len(HealthSample.__table__.columns))
        total = 0
        for start in range(0, len(rows), chunk_size):
            statement = sqlite_insert(HealthSample.__table__).values(rows[start : start + chunk_size])
            statement = statement.on_conflict_do_nothing(index_elements=["source_hash"])
            result = self.session.execute(statement)
            total += int(result.rowcount or 0)
        self.session.flush()
        return total


class WorkoutRepository(BaseRepository[Workout]):
    model = Workout

    def get_by_source_hash(self, source_hash: str) -> Workout | None:
        statement = select(Workout).where(Workout.source_hash == source_hash)
        return self.session.scalar(statement)

    def list_by_type(self, activity_type: str, *, limit: int = 1000) -> list[Workout]:
        statement = (
            select(Workout)
            .where(Workout.workout_activity_type == activity_type)
            .order_by(Workout.start_time_utc)
            .limit(limit)
        )
        return list(self.session.scalars(statement))


class ActivitySummaryRepository(BaseRepository[ActivitySummary]):
    model = ActivitySummary

    def get_by_source_hash(self, source_hash: str) -> ActivitySummary | None:
        statement = select(ActivitySummary).where(ActivitySummary.source_hash == source_hash)
        return self.session.scalar(statement)

    def list_by_date(self, local_date: date) -> list[ActivitySummary]:
        statement = (
            select(ActivitySummary)
            .where(ActivitySummary.local_date == local_date)
            .order_by(ActivitySummary.id)
        )
        return list(self.session.scalars(statement))


class SourceAssetRepository(BaseRepository[SourceAsset]):
    model = SourceAsset

    def get_by_file_sha256(self, file_sha256: str) -> SourceAsset | None:
        statement = select(SourceAsset).where(SourceAsset.file_sha256 == file_sha256)
        return self.session.scalar(statement)
