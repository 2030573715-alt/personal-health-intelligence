from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.models.activity_summary import ActivitySummary
from app.models.daily_metric import DailyMetric
from app.models.health_assessment import HealthAssessment
from app.models.health_baseline import HealthBaseline
from app.models.health_insight import HealthInsight
from app.models.health_sample import HealthSample
from app.models.source_asset import SourceAsset
from app.models.workout import Workout
from app.repositories import ImportBatchRepository
from tests.helpers import hash_for

DEFAULT_START = datetime(2026, 12, 1, 8, 0, tzinfo=timezone.utc)
DEFAULT_END = DEFAULT_START + timedelta(minutes=1)
DEFAULT_DAY = date(2026, 12, 1)


def make_batch(session: Session, *, label: str = "batch-1") -> int:
    batch = ImportBatchRepository(session).create(
        source_kind="directory",
        file_name="test-export.xml",
        file_sha256=hash_for(label),
        file_size_bytes=1024,
        status="running",
    )
    return batch.id


def sample_fields(batch_id: int, *, label: str = "sample-1", **overrides) -> dict:
    values = {
        "sample_type": "HKQuantityTypeIdentifierHeartRate",
        "value_numeric": 60.0,
        "value_text": None,
        "unit": "count/min",
        "original_unit": "count/min",
        "start_time_utc": DEFAULT_START,
        "end_time_utc": DEFAULT_END,
        "original_tz_offset_minutes": 480,
        "local_date": DEFAULT_DAY,
        "source_name": "Test Watch",
        "source_version": "1.0",
        "device_name": "Apple Watch",
        "device_hardware": "Watch5,2",
        "device_software": "10.0",
        "source_record_id": None,
        "source_hash": hash_for(label),
        "metadata_json": {"fixture": True},
        "import_batch_id": batch_id,
    }
    values.update(overrides)
    return values


def make_sample(batch_id: int, *, label: str = "sample-1", **overrides) -> HealthSample:
    return HealthSample(**sample_fields(batch_id, label=label, **overrides))


def make_workout(batch_id: int, *, label: str = "workout-1", **overrides) -> Workout:
    values = {
        "workout_activity_type": "HKWorkoutActivityTypeRunning",
        "start_time_utc": DEFAULT_START,
        "end_time_utc": DEFAULT_START + timedelta(minutes=30),
        "duration_min": 30.0,
        "distance_km": 5.0,
        "active_energy_kcal": 300.0,
        "avg_heart_rate": 150.0,
        "max_heart_rate": 180.0,
        "source_name": "Test Watch",
        "source_version": "1.0",
        "device_name": "Apple Watch",
        "device_hardware": "Watch5,2",
        "device_software": "10.0",
        "source_hash": hash_for(label),
        "metadata_json": {"fixture": True},
        "import_batch_id": batch_id,
    }
    values.update(overrides)
    return Workout(**values)


def make_activity_summary(batch_id: int, *, label: str = "summary-1", **overrides) -> ActivitySummary:
    values = {
        "local_date": DEFAULT_DAY,
        "active_energy_kcal": 500.0,
        "active_energy_goal_kcal": 400.0,
        "exercise_time_min": 45.0,
        "exercise_goal_min": 30.0,
        "stand_hours": 10.0,
        "stand_goal_hours": 12.0,
        "move_time_min": 20.0,
        "move_goal_min": 10.0,
        "source_hash": hash_for(label),
        "metadata_json": {"fixture": True},
        "import_batch_id": batch_id,
    }
    values.update(overrides)
    return ActivitySummary(**values)


def make_source_asset(batch_id: int, *, label: str = "asset-1", **overrides) -> SourceAsset:
    values = {
        "asset_type": "ecg_csv",
        "file_name": "ecg_2026-12-01.csv",
        "file_sha256": hash_for(label),
        "file_size_bytes": 12345,
        "record_count": 15360,
        "started_at_utc": DEFAULT_START,
        "ended_at_utc": DEFAULT_END,
        "metadata_json": {"fixture": True},
        "import_batch_id": batch_id,
    }
    values.update(overrides)
    return SourceAsset(**values)


def make_daily_metric(*, metric: str = "heart_rate", local_date: date = DEFAULT_DAY, **overrides) -> DailyMetric:
    values = {
        "local_date": local_date,
        "metric": metric,
        "value_mean": 60.0,
        "value_median": 60.0,
        "value_min": 50.0,
        "value_max": 70.0,
        "value_sum": None,
        "sample_count": 10,
        "unit": "count/min",
        "algorithm_version": "v1",
    }
    values.update(overrides)
    return DailyMetric(**values)


def make_baseline(*, metric: str = "heart_rate", **overrides) -> HealthBaseline:
    values = {
        "metric": metric,
        "window_start": date(2026, 9, 1),
        "window_end": date(2026, 11, 30),
        "window_days": 90,
        "center_value": 60.0,
        "dispersion_low": 55.0,
        "dispersion_high": 65.0,
        "unit": "count/min",
        "sample_count": 100,
        "valid_day_count": 60,
        "algorithm_version": "v1",
    }
    values.update(overrides)
    return HealthBaseline(**values)


def make_assessment(*, metric: str | None = "heart_rate", **overrides) -> HealthAssessment:
    values = {
        "dimension": "heart",
        "metric": metric,
        "period_start": date(2026, 11, 1),
        "period_end": date(2026, 11, 30),
        "current_period_value": 61.0,
        "reference_period_value": 60.0,
        "trend_label": "stable",
        "deviation": 0.1,
        "data_sufficiency": "sufficient",
        "rule_version": "v1",
        "evidence_json": {"metric": metric, "days": 28},
    }
    values.update(overrides)
    return HealthAssessment(**values)


def make_insight(assessment_id: int | None = None, **overrides) -> HealthInsight:
    values = {
        "insight_type": "weekly_summary",
        "assessment_id": assessment_id,
        "metric": "heart_rate",
        "period_start": date(2026, 11, 23),
        "period_end": date(2026, 11, 29),
        "evidence_json": {"summary": "fixture"},
        "text": None,
        "model_id": None,
        "prompt_version": "v1",
        "generated_at": None,
        "status": "draft",
        "error_message": None,
    }
    values.update(overrides)
    return HealthInsight(**values)
