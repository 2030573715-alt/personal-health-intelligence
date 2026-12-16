from __future__ import annotations

from datetime import datetime

from sqlalchemy import select

from app.models.import_batch import ImportBatch
from app.models.mixins import utcnow
from app.models.sync_state import SyncState
from app.repositories.base import BaseRepository


class ImportBatchRepository(BaseRepository[ImportBatch]):
    model = ImportBatch

    def create(
        self,
        *,
        source_kind: str | None = None,
        file_name: str | None = None,
        file_sha256: str | None = None,
        file_size_bytes: int | None = None,
        status: str = "pending",
        started_at: datetime | None = None,
    ) -> ImportBatch:
        batch = ImportBatch(
            source_kind=source_kind,
            file_name=file_name,
            file_sha256=file_sha256,
            file_size_bytes=file_size_bytes,
            started_at=started_at or utcnow(),
            status=status,
        )
        return self.add(batch)

    def get_by_file_sha256(self, file_sha256: str) -> ImportBatch | None:
        statement = (
            select(ImportBatch)
            .where(ImportBatch.file_sha256 == file_sha256)
            .order_by(ImportBatch.id.desc())
            .limit(1)
        )
        return self.session.scalar(statement)

    def list_by_status(self, status: str) -> list[ImportBatch]:
        statement = select(ImportBatch).where(ImportBatch.status == status).order_by(ImportBatch.id.desc())
        return list(self.session.scalars(statement))

    def update_status(
        self,
        batch: ImportBatch,
        status: str,
        *,
        error_summary: str | None = None,
        finished_at: datetime | None = None,
    ) -> ImportBatch:
        batch.status = status
        batch.error_summary = error_summary
        if finished_at is not None:
            batch.finished_at = finished_at
        elif status in {"completed", "failed"} and batch.finished_at is None:
            batch.finished_at = utcnow()
        self.session.flush()
        return batch

    def add_counts(self, batch: ImportBatch, **deltas: int) -> ImportBatch:
        allowed = {
            "records_seen",
            "records_inserted",
            "records_skipped_duplicate",
            "records_skipped_nested",
            "records_unsupported",
            "records_failed",
            "workouts_inserted",
            "activity_summaries_inserted",
        }
        unknown = set(deltas) - allowed
        if unknown:
            raise AttributeError(f"Unknown batch counter(s): {sorted(unknown)}")
        for key, value in deltas.items():
            setattr(batch, key, getattr(batch, key) + int(value))
        self.session.flush()
        return batch


class SyncStateRepository(BaseRepository[SyncState]):
    model = SyncState

    def get_by_source_type(self, source_type: str) -> SyncState | None:
        statement = select(SyncState).where(SyncState.source_type == source_type)
        return self.session.scalar(statement)

    def create(self, source_type: str, *, status: str = "not_configured") -> SyncState:
        return self.add(SyncState(source_type=source_type, status=status))
