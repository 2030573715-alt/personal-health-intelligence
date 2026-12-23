from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy import select

from app.importers.import_service import ImportFailed, import_package
from app.models.import_batch import ImportBatch
from app.models.source_asset import SourceAsset
from app.repositories import (
    ActivitySummaryRepository,
    HealthSampleRepository,
    ImportBatchRepository,
    SourceAssetRepository,
    WorkoutRepository,
)
from tests.import_fixtures import make_zip, write_mini_package


def test_import_mini_directory_creates_batch_and_rows(tmp_path: Path, session_factory) -> None:
    root = write_mini_package(tmp_path)
    outcome = import_package(root, session_factory=session_factory)
    assert outcome.status == "completed"
    assert outcome.summary["records_inserted"] == 4
    assert outcome.summary["hrv_beats"] == 2

    with session_factory() as session:
        batch = session.get(ImportBatch, outcome.batch_id)
        assert batch is not None
        assert batch.status == "completed"
        assert batch.finished_at is not None
        assert batch.records_seen == 4
        assert batch.records_inserted == 4
        assert batch.records_skipped_duplicate == 0
        assert batch.records_skipped_nested == 1
        assert batch.records_failed == 0
        assert batch.workouts_inserted == 1
        assert batch.activity_summaries_inserted == 1
        assert batch.summary_json["source_assets_seen"] == 4
        assert batch.summary_json["source_assets_inserted"] == 4
        assert batch.summary_json["hrv_beat_records"] == 1

        assert HealthSampleRepository(session).count() == 4
        assert WorkoutRepository(session).count() == 1
        assert ActivitySummaryRepository(session).count() == 1
        assert SourceAssetRepository(session).count() == 4
        hr = next(
            sample
            for sample in HealthSampleRepository(session).list()
            if sample.sample_type == "HKQuantityTypeIdentifierHeartRate"
        )
        assert hr.source_record_id == "SYNC-1"
        assert hr.metadata_json["HKMetadataKeySyncIdentifier"] == "SYNC-1"
        assert hr.unit == "count/min"
        asset = session.scalar(
            select(SourceAsset).where(SourceAsset.asset_type == "healthkit_xml")
        )
        assert asset.record_count == 4
        assert asset.metadata_json["relative_path"] == "export.xml"


def test_reimport_is_idempotent(tmp_path: Path, session_factory) -> None:
    root = write_mini_package(tmp_path)
    first = import_package(root, session_factory=session_factory)
    second = import_package(root, session_factory=session_factory)
    assert first.status == second.status == "completed"
    assert second.summary["records_inserted"] == 0
    assert second.summary["records_skipped_duplicate"] == 4
    assert second.summary["workouts_inserted"] == 0
    assert second.summary["activity_summaries_inserted"] == 0
    assert second.summary["source_assets_inserted"] == 0
    assert second.summary["source_assets_skipped_duplicate"] == 4

    with session_factory() as session:
        assert HealthSampleRepository(session).count() == 4
        assert WorkoutRepository(session).count() == 1
        assert ActivitySummaryRepository(session).count() == 1
        assert SourceAssetRepository(session).count() == 4
        assert ImportBatchRepository(session).count() == 2
        second_batch = session.get(ImportBatch, second.batch_id)
        assert second_batch.records_skipped_duplicate == 4


def test_import_zip_uses_same_pipeline(tmp_path: Path, session_factory) -> None:
    root = write_mini_package(tmp_path)
    zip_path = make_zip(root, tmp_path / "mini.zip")
    outcome = import_package(zip_path, session_factory=session_factory)
    assert outcome.status == "completed"
    assert outcome.summary["source_kind"] == "zip"
    assert outcome.summary["records_inserted"] == 4
    assert outcome.summary["source_assets_inserted"] == 4


def test_failed_import_cleans_rows_and_can_be_retried(tmp_path: Path, session_factory, monkeypatch) -> None:
    root = write_mini_package(tmp_path)
    original = HealthSampleRepository.bulk_insert_ignore_conflicts
    calls = {"count": 0}

    def failing_insert(self, rows):
        calls["count"] += 1
        if calls["count"] == 2:
            raise RuntimeError("simulated database failure")
        return original(self, rows)

    with monkeypatch.context() as context:
        context.setattr(HealthSampleRepository, "bulk_insert_ignore_conflicts", failing_insert)
        with pytest.raises(ImportFailed) as exc_info:
            import_package(root, chunk_size=1, session_factory=session_factory)
    failed_batch_id = exc_info.value.batch_id

    with session_factory() as session:
        batch = session.get(ImportBatch, failed_batch_id)
        assert batch.status == "failed"
        assert "simulated database failure" in (batch.error_summary or "")
        assert batch.summary_json["failed_cleanup"] is True
        assert HealthSampleRepository(session).count() == 0
        assert WorkoutRepository(session).count() == 0
        assert ActivitySummaryRepository(session).count() == 0
        assert SourceAssetRepository(session).count() == 0

    retry = import_package(root, session_factory=session_factory)
    assert retry.status == "completed"
    with session_factory() as session:
        assert HealthSampleRepository(session).count() == 4
        assert ImportBatchRepository(session).count() == 2


def test_import_single_xml(tmp_path: Path, session_factory) -> None:
    root = write_mini_package(tmp_path)
    outcome = import_package(root / "export.xml", session_factory=session_factory)
    assert outcome.status == "completed"
    assert outcome.summary["source_kind"] == "xml"
    assert outcome.summary["records_inserted"] == 4
    assert outcome.summary["source_assets_seen"] == 1


def test_import_package_respects_windows_sqlite_variable_limit(
    tmp_path: Path, db_engine, session_factory
) -> None:
    """The default 5000-sample flush is 95000 parameters, above the 32766
    limit of Windows' bundled SQLite.  Lower the limit to 999 and import a
    synthetic package to exercise the same split end-to-end."""

    import sqlite3

    from sqlalchemy import event

    from tests.import_fixtures import write_mini_package

    def lower_limit(dbapi_connection, _connection_record) -> None:
        dbapi_connection.setlimit(sqlite3.SQLITE_LIMIT_VARIABLE_NUMBER, 999)

    event.listen(db_engine, "connect", lower_limit)
    try:
        root = write_mini_package(tmp_path)
        records = []
        for i in range(120):
            records.append(
                '<Record type="HKQuantityTypeIdentifierHeartRate" sourceName="Test Watch" '
                'sourceVersion="1.0" creationDate="2026-12-01 08:00:05 +0800" '
                f'startDate="2026-12-01 08:00:{i % 60:02d} +0800" '
                f'endDate="2026-12-01 08:01:{i % 60:02d} +0800" value="{60 + i}" unit="count/min"/>'
            )
        xml = (
            '<?xml version="1.0" encoding="UTF-8"?><HealthData locale="zh_CN">'
            + "".join(records)
            + "</HealthData>"
        )
        (root / "export.xml").write_text(xml, encoding="utf-8")

        outcome = import_package(root, session_factory=session_factory)

        assert outcome.status == "completed"
        assert outcome.summary["records_inserted"] == 120
        assert outcome.summary["invalid_records"] == 0
    finally:
        event.remove(db_engine, "connect", lower_limit)
