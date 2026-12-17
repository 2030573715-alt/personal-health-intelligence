from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from sqlalchemy import delete
from sqlalchemy.orm import Session, sessionmaker

from app.db.session import get_session_factory, session_scope
from app.importers.apple_health_xml import ParseStats, iter_health_items
from app.importers.package_inspector import PreparedPackage, prepare_package
from app.models.activity_summary import ActivitySummary
from app.models.health_sample import HealthSample
from app.models.import_batch import ImportBatch
from app.models.source_asset import SourceAsset
from app.models.workout import Workout
from app.repositories import (
    ActivitySummaryRepository,
    HealthSampleRepository,
    ImportBatchRepository,
    SourceAssetRepository,
    WorkoutRepository,
)
from app.models.mixins import utcnow

logger = logging.getLogger(__name__)


class ImportFailed(RuntimeError):
    """Raised after a batch has been marked failed and cleaned up."""

    def __init__(self, batch_id: int, message: str) -> None:
        super().__init__(message)
        self.batch_id = batch_id


@dataclass(slots=True)
class ImportOutcome:
    batch_id: int
    status: str
    summary: dict[str, Any]


def _cleanup_failed_batch(
    batch_id: int,
    error: Exception,
    session_factory: sessionmaker[Session],
    *,
    partial_summary: dict[str, Any] | None = None,
) -> None:
    """Delete partial child rows, mark batch failed, keep an auditable batch row."""

    try:
        with session_scope(session_factory) as session:
            for model in (HealthSample, Workout, ActivitySummary, SourceAsset):
                session.execute(delete(model).where(model.import_batch_id == batch_id))
            batch = session.get(ImportBatch, batch_id)
            if batch is not None:
                batch.status = "failed"
                batch.finished_at = utcnow()
                batch.records_inserted = 0
                batch.records_skipped_duplicate = 0
                batch.workouts_inserted = 0
                batch.activity_summaries_inserted = 0
                batch.error_summary = f"{type(error).__name__}: {str(error)}"[:2000]
                if partial_summary is not None:
                    batch.summary_json = {**(batch.summary_json or {}), **partial_summary, "failed_cleanup": True}
    except Exception:  # pragma: no cover - last-resort guard
        logger.exception("Failed to clean up import batch %s", batch_id)


def import_package(
    source_path: str | Path,
    *,
    source_kind: str | None = None,
    chunk_size: int = 5000,
    index_assets: bool = True,
    session_factory: sessionmaker[Session] | None = None,
) -> ImportOutcome:
    """Import a directory, ZIP, or single XML into SQLite.

    The source files are read-only. On a parse/write failure all child rows for
    this batch are deleted and the batch row is kept as `failed` with counts and
    error summary. Re-importing the same source is idempotent through source_hash.
    """

    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")
    factory = session_factory or get_session_factory()
    started = time.time()
    prepared: PreparedPackage | None = None
    batch_id: int | None = None

    try:
        prepared = prepare_package(source_path)
        with session_scope(factory) as session:
            batch = ImportBatchRepository(session).create(
                source_kind=source_kind or prepared.source_kind,
                file_name=prepared.input_file_name,
                file_sha256=prepared.input_sha256,
                file_size_bytes=prepared.input_size_bytes,
                status="running",
            )
            batch_id = batch.id
            main_asset = next(a for a in prepared.assets if a.asset_type == "healthkit_xml")
            batch.summary_json = {
                "main_xml": {
                    "file_name": prepared.main_xml.name,
                    "sha256": main_asset.file_sha256,
                    "size_bytes": main_asset.file_size_bytes,
                }
            }

        stats = ParseStats()
        inserted_samples = 0
        sample_buffer: list[dict[str, Any]] = []
        workout_rows: list[dict[str, Any]] = []
        activity_rows: list[dict[str, Any]] = []
        session = factory()

        def flush_samples() -> None:
            nonlocal inserted_samples
            if not sample_buffer:
                return
            inserted = HealthSampleRepository(session).bulk_insert_ignore_conflicts(sample_buffer)
            inserted_samples += inserted
            batch = session.get(ImportBatch, batch_id)
            batch.records_seen = stats.top_level_records
            batch.records_inserted = inserted_samples
            valid_seen = stats.top_level_records - stats.invalid_records
            batch.records_skipped_duplicate = valid_seen - inserted_samples
            batch.records_failed = stats.invalid_records
            batch.records_skipped_nested = stats.skipped_nested_records
            batch.records_unsupported = sum(stats.unsupported_top_level.values())
            session.commit()
            sample_buffer.clear()

        for kind, row in iter_health_items(prepared.main_xml, stats):
            if kind == "sample":
                sample_buffer.append({**row, "import_batch_id": batch_id})
                if len(sample_buffer) >= chunk_size:
                    flush_samples()
            elif kind == "workout":
                workout_rows.append({**row, "import_batch_id": batch_id})
            elif kind == "activity_summary":
                activity_rows.append({**row, "import_batch_id": batch_id})

        flush_samples()
        if session.in_transaction():
            session.commit()

        inserted_workouts = WorkoutRepository(session).insert_ignore_conflicts(
            workout_rows, ["source_hash"]
        )
        inserted_activities = ActivitySummaryRepository(session).insert_ignore_conflicts(
            activity_rows, ["source_hash"]
        )
        session.commit()

        inserted_assets = 0
        if index_assets:
            asset_rows: list[dict[str, Any]] = []
            for asset in prepared.assets:
                record_count = asset.record_count
                if asset.asset_type == "healthkit_xml":
                    record_count = stats.top_level_records
                asset_rows.append(
                    {
                        "asset_type": asset.asset_type,
                        "file_name": asset.file_name,
                        "file_sha256": asset.file_sha256,
                        "file_size_bytes": asset.file_size_bytes,
                        "record_count": record_count,
                        "started_at_utc": None,
                        "ended_at_utc": None,
                        "metadata_json": asset.metadata,
                        "import_batch_id": batch_id,
                    }
                )
            inserted_assets = SourceAssetRepository(session).insert_ignore_conflicts(
                asset_rows, ["file_sha256"]
            )
            session.commit()

        summary = stats.as_summary()
        summary.update(
            {
                "source_kind": prepared.source_kind,
                "input_file_name": prepared.input_file_name,
                "input_sha256": prepared.input_sha256,
                "input_size_bytes": prepared.input_size_bytes,
                "chunk_size": chunk_size,
                "workouts_inserted": inserted_workouts,
                "workouts_skipped_duplicate": stats.workouts - stats.invalid_workouts - inserted_workouts,
                "activity_summaries_inserted": inserted_activities,
                "activity_summaries_skipped_duplicate": stats.activity_summaries - stats.invalid_activity_summaries - inserted_activities,
                "source_assets_indexed": index_assets,
                "source_assets_seen": len(prepared.assets),
                "source_assets_inserted": inserted_assets,
                "source_assets_skipped_duplicate": (len(prepared.assets) - inserted_assets) if index_assets else 0,
                "records_inserted": inserted_samples,
                "records_skipped_duplicate": (stats.top_level_records - stats.invalid_records) - inserted_samples,
                "elapsed_seconds": round(time.time() - started, 2),
            }
        )

        batch = session.get(ImportBatch, batch_id)
        batch.records_seen = stats.top_level_records
        batch.records_inserted = inserted_samples
        batch.records_skipped_duplicate = (
            (stats.top_level_records - stats.invalid_records) - inserted_samples
        )
        batch.records_failed = stats.invalid_records
        batch.records_skipped_nested = stats.skipped_nested_records
        batch.records_unsupported = sum(stats.unsupported_top_level.values())
        batch.workouts_inserted = inserted_workouts
        batch.activity_summaries_inserted = inserted_activities
        batch.status = "completed"
        batch.finished_at = utcnow()
        batch.error_summary = None
        batch.summary_json = summary
        session.commit()
        session.close()
        return ImportOutcome(batch_id=batch_id, status="completed", summary=summary)
    except Exception as exc:
        if batch_id is not None:
            try:
                if "session" in locals() and session is not None:
                    session.rollback()
                    session.close()
            except Exception:
                pass
            partial_summary = {"failed_stage": type(exc).__name__}
            _cleanup_failed_batch(batch_id, exc, factory, partial_summary=partial_summary)
            raise ImportFailed(batch_id, f"Import failed: {type(exc).__name__}: {exc}") from exc
        raise
    finally:
        if prepared is not None:
            prepared.cleanup()
