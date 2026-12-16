from __future__ import annotations

from datetime import date, datetime, timezone

from app.models.health_assessment import HealthAssessment
from app.models.health_insight import HealthInsight
from app.repositories import (
    ActivitySummaryRepository,
    DailyMetricRepository,
    HealthAssessmentRepository,
    HealthBaselineRepository,
    HealthInsightRepository,
    HealthSampleRepository,
    ImportBatchRepository,
    SourceAssetRepository,
    SyncStateRepository,
    WorkoutRepository,
)
from tests.factories import (
    DEFAULT_DAY,
    make_activity_summary,
    make_assessment,
    make_baseline,
    make_batch,
    make_daily_metric,
    make_insight,
    make_sample,
    make_source_asset,
    make_workout,
)
from tests.helpers import hash_for


def test_import_batch_crud_and_counters(session) -> None:
    repo = ImportBatchRepository(session)
    batch = repo.create(source_kind="directory", file_name="export.xml", file_sha256=hash_for("batch"))
    assert batch.id is not None
    assert repo.get(batch.id) is not None
    assert repo.get_by_file_sha256(hash_for("batch")) is batch
    assert repo.list_by_status("pending") == [batch]

    repo.add_counts(batch, records_seen=10, records_inserted=8)
    repo.update_status(batch, "completed")
    assert batch.records_seen == 10
    assert batch.records_inserted == 8
    assert batch.status == "completed"
    assert batch.finished_at is not None

    repo.delete(batch)
    assert repo.get(batch.id) is None
    assert repo.count() == 0


def test_health_sample_crud_and_queries(session) -> None:
    batch_id = make_batch(session)
    repo = HealthSampleRepository(session)
    first = make_sample(batch_id, label="sample-1")
    second = make_sample(batch_id, label="sample-2", value_numeric=72.0)
    repo.add_many([first, second])
    assert repo.count_for_batch(batch_id) == 2
    assert repo.count_by_type()["HKQuantityTypeIdentifierHeartRate"] == 2
    assert repo.get_by_source_hash(hash_for("sample-1")).id == first.id
    assert len(repo.list_by_type("HKQuantityTypeIdentifierHeartRate", start_date=DEFAULT_DAY, end_date=DEFAULT_DAY)) == 2

    repo.update(first, value_numeric=65.0)
    assert repo.get(first.id).value_numeric == 65.0
    assert repo.list_by_type("HKQuantityTypeIdentifierHeartRate", start_date=date(2026, 12, 2)) == []

    repo.delete(first)
    assert repo.count() == 1


def test_workout_activity_summary_and_source_asset(session) -> None:
    batch_id = make_batch(session)
    workout = make_workout(batch_id, label="workout-a")
    activity = make_activity_summary(batch_id, label="activity-a")
    asset = make_source_asset(batch_id, label="asset-a")

    workout_repo = WorkoutRepository(session)
    workout_repo.add(workout)
    assert workout_repo.get_by_source_hash(hash_for("workout-a")) is workout
    assert workout_repo.list_by_type("HKWorkoutActivityTypeRunning") == [workout]

    activity_repo = ActivitySummaryRepository(session)
    activity_repo.add(activity)
    assert activity_repo.get_by_source_hash(hash_for("activity-a")) is activity
    assert activity_repo.list_by_date(DEFAULT_DAY) == [activity]

    asset_repo = SourceAssetRepository(session)
    asset_repo.add(asset)
    assert asset_repo.get_by_file_sha256(hash_for("asset-a")) is asset


def test_daily_metric_upsert_and_series(session) -> None:
    repo = DailyMetricRepository(session)
    repo.upsert(
        local_date=DEFAULT_DAY,
        metric="heart_rate",
        values={"value_mean": 60.0, "value_min": 50.0, "value_max": 70.0, "sample_count": 10, "unit": "count/min"},
    )
    repo.upsert(
        local_date=DEFAULT_DAY,
        metric="heart_rate",
        values={"value_mean": 61.0, "value_min": 51.0, "value_max": 71.0, "sample_count": 12, "unit": "count/min"},
    )
    assert repo.count() == 1
    metric = repo.get_by_date("heart_rate", DEFAULT_DAY)
    assert metric.value_mean == 61.0
    assert metric.sample_count == 12
    assert [item.id for item in repo.list_series("heart_rate", start_date=DEFAULT_DAY, end_date=DEFAULT_DAY)] == [metric.id]


def test_baseline_assessment_insight_repositories(session) -> None:
    baseline = make_baseline()
    HealthBaselineRepository(session).add(baseline)
    assert HealthBaselineRepository(session).get_latest("heart_rate") is baseline

    assessment = make_assessment()
    HealthAssessmentRepository(session).add(assessment)
    assert HealthAssessmentRepository(session).list_by_dimension("heart") == [assessment]

    insight = make_insight(assessment.id)
    HealthInsightRepository(session).add(insight)
    assert HealthInsightRepository(session).list_recent()[0] is insight


def test_sync_state_repository(session) -> None:
    repo = SyncStateRepository(session)
    state = repo.create("healthkit")
    assert repo.get_by_source_type("healthkit") is state
    assert state.status == "not_configured"
    assert repo.count() == 1
