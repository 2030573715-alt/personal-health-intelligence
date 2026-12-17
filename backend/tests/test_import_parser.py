from __future__ import annotations

from datetime import date, datetime, timezone
from pathlib import Path

import pytest

from app.importers.apple_health_xml import (
    ParseStats,
    iter_health_items,
    parse_apple_datetime,
    parse_device,
    record_source_hash,
)
from tests.import_fixtures import write_mini_package


def test_parse_apple_datetime_and_timezone() -> None:
    utc, offset, local_day = parse_apple_datetime("2026-12-01 08:00:00 +0800")
    assert utc == datetime(2026, 12, 1, 0, 0, tzinfo=timezone.utc)
    assert offset == 480
    assert local_day == date(2026, 12, 1)
    with pytest.raises(ValueError):
        parse_apple_datetime("not a date")


def test_parse_device_ignores_memory_address() -> None:
    device = parse_device(
        "<<HKDevice: 0xdeadbeef>, name:Apple Watch, manufacturer:Apple Inc., "
        "model:Watch, hardware:Watch5,2, software:10.6.1>"
    )
    assert device["name"] == "Apple Watch"
    assert device["hardware"] == "Watch5,2"
    assert device["software"] == "10.6.1"
    assert device["model"] == "Watch"
    assert "0xdeadbeef" not in (device["name"] or "")


def test_source_hash_distinguishes_creation_date() -> None:
    record = {
        "sample_type": "HKQuantityTypeIdentifierHeartRate",
        "start_raw": "2026-12-01 08:00:00 +0800",
        "end_raw": "2026-12-01 08:01:00 +0800",
        "value_raw": "60",
        "unit": "count/min",
        "source_name": "Test Watch",
        "source_version": "1.0",
        "source_record_id": None,
    }
    device = {"name": "Apple Watch", "hardware": "Watch5,2", "software": "10.0"}
    first = record_source_hash(record, device, "2026-12-01 08:00:05 +0800")
    second = record_source_hash(record, device, "2026-12-01 08:00:06 +0800")
    assert first != second
    assert len(first) == 64
    assert record_source_hash(record, device, "2026-12-01 08:00:05 +0800") == first


def test_parser_counts_and_normalizes_mini_package(tmp_path: Path) -> None:
    root = write_mini_package(tmp_path)
    stats = ParseStats()
    items = list(iter_health_items(root / "export.xml", stats))
    assert len([1 for kind, _ in items if kind == "sample"]) == 4
    assert len([1 for kind, _ in items if kind == "workout"]) == 1
    assert len([1 for kind, _ in items if kind == "activity_summary"]) == 1
    assert stats.top_level_records == 4
    assert stats.skipped_nested_records == 1
    assert stats.workouts == 1
    assert stats.activity_summaries == 1
    assert stats.hrv_beat_records == 1
    assert stats.hrv_beats == 2
    assert stats.locale == "zh_CN"
    assert stats.export_version is None
    assert stats.invalid_records == 0

    rows = [row for kind, row in items if kind == "sample"]
    hr = next(row for row in rows if row["sample_type"] == "HKQuantityTypeIdentifierHeartRate")
    assert hr["value_numeric"] == 60.0
    assert hr["local_date"] == date(2026, 12, 1)
    assert hr["start_time_utc"] == datetime(2026, 12, 1, 0, 0, tzinfo=timezone.utc)
    assert hr["original_tz_offset_minutes"] == 480
    assert hr["source_record_id"] == "SYNC-1"
    assert hr["metadata_json"]["HKMetadataKeySyncIdentifier"] == "SYNC-1"
    assert hr["metadata_json"]["_source_creation_date"] == "2026-12-01 08:00:05 +0800"
    assert len(hr["source_hash"]) == 64

    sleep = next(row for row in rows if row["sample_type"] == "HKCategoryTypeIdentifierSleepAnalysis")
    assert sleep["value_numeric"] is None
    assert sleep["value_text"] == "HKCategoryValueSleepAnalysisAsleepCore"

    workout = next(row for kind, row in items if kind == "workout")
    assert workout["duration_min"] == 30.0
    assert workout["distance_km"] == 5.0
    assert workout["active_energy_kcal"] == 300.0
    assert workout["avg_heart_rate"] == 150.0
    assert workout["max_heart_rate"] == 180.0
    assert workout["metadata_json"]["HKIndoorWorkout"] == "0"

    summary = next(row for kind, row in items if kind == "activity_summary")
    assert summary["local_date"] == date(2026, 12, 1)
    assert summary["active_energy_kcal"] == 500.0
    assert summary["exercise_time_min"] == 45.0
    assert summary["stand_hours"] == 10.0
