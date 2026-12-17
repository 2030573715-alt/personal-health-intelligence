from __future__ import annotations

from datetime import date

from sqlalchemy import select

from app.analytics.daily_metrics import rebuild_daily_metrics
from app.models.daily_metric import DailyMetric
from tests.analytics_fixtures import add_sample, local_utc, make_analytics_batch
from tests.factories import make_activity_summary, make_workout

SLEEP = "HKCategoryTypeIdentifierSleepAnalysis"
STEPS = "HKQuantityTypeIdentifierStepCount"
ACTIVE = "HKQuantityTypeIdentifierActiveEnergyBurned"
EXERCISE = "HKQuantityTypeIdentifierAppleExerciseTime"
HR = "HKQuantityTypeIdentifierHeartRate"
SPO2 = "HKQuantityTypeIdentifierOxygenSaturation"

WATCH5 = "yh的iWatch Series5"
WATCH11 = "yh的iWatch Series11"
PHONE = "yh的iPhone15pm"
HUAWEI = "华为运动健康"


def metric(session, key: str, day: date) -> DailyMetric | None:
    return session.scalar(
        select(DailyMetric).where(
            DailyMetric.metric == key, DailyMetric.local_date == day
        )
    )


def test_point_metric_source_priority_and_stats(session) -> None:
    batch_id = make_analytics_batch(session)
    add_sample(
        session, batch_id, "hr-s5", HR,
        start_utc=local_utc(2026, 12, 1, 9), end_utc=local_utc(2026, 12, 1, 9, 1),
        value_numeric=60, source_name=WATCH5, unit="count/min",
    )
    add_sample(
        session, batch_id, "hr-s11", HR,
        start_utc=local_utc(2026, 12, 1, 10), end_utc=local_utc(2026, 12, 1, 10, 1),
        value_numeric=100, source_name=WATCH11, unit="count/min",
    )
    # A high-frequency non-Watch source on the same day must not enter the
    # Watch-primary daily value.
    for index in range(5):
        add_sample(
            session, batch_id, f"hr-huawei-{index}", HR,
            start_utc=local_utc(2026, 12, 1, 11, index),
            end_utc=local_utc(2026, 12, 1, 11, index + 1),
            value_numeric=200, source_name=HUAWEI, device_name=None, unit="count/min",
        )
    add_sample(
        session, batch_id, "hr-huawei-fallback-1", HR,
        start_utc=local_utc(2026, 12, 2, 9), end_utc=local_utc(2026, 12, 2, 9, 1),
        value_numeric=70, source_name=HUAWEI, device_name=None, unit="count/min",
    )
    add_sample(
        session, batch_id, "hr-huawei-fallback-2", HR,
        start_utc=local_utc(2026, 12, 2, 10), end_utc=local_utc(2026, 12, 2, 10, 1),
        value_numeric=80, source_name=HUAWEI, device_name=None, unit="count/min",
    )
    session.flush()

    result = rebuild_daily_metrics(session)
    assert result.total_rows >= 2
    day1 = metric(session, "heart_rate", date(2026, 12, 1))
    assert day1 is not None
    assert day1.value_mean == 80.0
    assert day1.value_median == 80.0
    assert day1.value_min == 60.0
    assert day1.value_max == 100.0
    assert day1.sample_count == 2
    assert day1.unit == "count/min"
    assert day1.algorithm_version == "daily-v1"

    day2 = metric(session, "heart_rate", date(2026, 12, 2))
    assert day2 is not None
    assert day2.value_mean == 75.0
    assert day2.sample_count == 2
    assert metric(session, "heart_rate", date(2026, 12, 3)) is None


def test_sleep_night_attribution_stages_and_source_fallback(session) -> None:
    batch_id = make_analytics_batch(session)
    # Night of 2026-12-02 (local time). Segments start on Dec 1 and Dec 2 but
    # must all be attributed to the waking date.
    segments = [
        ("sleep-core", local_utc(2026, 12, 1, 23), local_utc(2026, 12, 2, 0, 30),
         "HKCategoryValueSleepAnalysisAsleepCore", WATCH5, "Apple Watch"),
        ("sleep-deep", local_utc(2026, 12, 2, 0, 30), local_utc(2026, 12, 2, 6),
         "HKCategoryValueSleepAnalysisAsleepDeep", WATCH5, "Apple Watch"),
        ("sleep-rem", local_utc(2026, 12, 2, 6), local_utc(2026, 12, 2, 7),
         "HKCategoryValueSleepAnalysisAsleepREM", WATCH5, "Apple Watch"),
        ("sleep-awake", local_utc(2026, 12, 2, 7), local_utc(2026, 12, 2, 7, 30),
         "HKCategoryValueSleepAnalysisAwake", WATCH5, "Apple Watch"),
        ("sleep-inbed", local_utc(2026, 12, 1, 22, 45), local_utc(2026, 12, 2, 7, 30),
         "HKCategoryValueSleepAnalysisInBed", WATCH5, "Apple Watch"),
        ("sleep-phone-inbed", local_utc(2026, 12, 1, 22), local_utc(2026, 12, 2, 7, 30),
         "HKCategoryValueSleepAnalysisInBed", PHONE, "iPhone"),
        # Huawei fallback night
        ("huaiwei-asleep", local_utc(2026, 12, 2, 23), local_utc(2026, 12, 3, 6),
         "HKCategoryValueSleepAnalysisAsleepUnspecified", HUAWEI, None),
        # iPhone InBed only: must not become sleep_total=0
        ("phone-inbed-only", local_utc(2026, 12, 3, 22), local_utc(2026, 12, 4, 7),
         "HKCategoryValueSleepAnalysisInBed", PHONE, "iPhone"),
    ]
    for label, start, end, category, source, device in segments:
        add_sample(
            session, batch_id, label, SLEEP,
            start_utc=start, end_utc=end, value_text=category,
            source_name=source, device_name=device,
            unit=None, original_unit=None,
        )
    session.flush()
    rebuild_daily_metrics(session)

    day2 = date(2026, 12, 2)
    total = metric(session, "sleep_total", day2)
    assert total is not None
    assert total.value_sum == 480.0
    assert total.sample_count == 3
    assert metric(session, "sleep_core", day2).value_sum == 90.0
    assert metric(session, "sleep_deep", day2).value_sum == 330.0
    assert metric(session, "sleep_rem", day2).value_sum == 60.0
    assert metric(session, "sleep_awake", day2).value_sum == 30.0
    assert metric(session, "sleep_inbed", day2).value_sum == 525.0
    assert metric(session, "sleep_total", date(2026, 12, 1)) is None

    day3 = date(2026, 12, 3)
    assert metric(session, "sleep_total", day3).value_sum == 420.0
    assert metric(session, "sleep_inbed", day3) is None

    day4 = date(2026, 12, 4)
    assert metric(session, "sleep_total", day4) is None
    assert metric(session, "sleep_inbed", day4).value_sum == 540.0


def test_steps_interval_proration_and_per_minute_priority(session) -> None:
    batch_id = make_analytics_batch(session)
    # minute 10:00: Watch (30 of 30s) beats phone (50 of 2 min)
    # minute 10:01: phone only -> 50
    # minute 10:02: Watch (20) -> 20
    add_sample(
        session, batch_id, "step-watch-1", STEPS,
        start_utc=local_utc(2026, 12, 1, 10, 0, 0),
        end_utc=local_utc(2026, 12, 1, 10, 0, 30),
        value_numeric=30, source_name=WATCH5, unit="count",
    )
    add_sample(
        session, batch_id, "step-phone", STEPS,
        start_utc=local_utc(2026, 12, 1, 10, 0, 0),
        end_utc=local_utc(2026, 12, 1, 10, 2, 0),
        value_numeric=100, source_name=PHONE, device_name="iPhone", unit="count",
    )
    add_sample(
        session, batch_id, "step-watch-2", STEPS,
        start_utc=local_utc(2026, 12, 1, 10, 2, 0),
        end_utc=local_utc(2026, 12, 1, 10, 3, 0),
        value_numeric=20, source_name=WATCH5, unit="count",
    )
    session.flush()
    rebuild_daily_metrics(session)
    steps = metric(session, "steps", date(2026, 12, 1))
    assert steps is not None
    assert steps.value_sum == 100.0
    assert steps.sample_count == 3
    assert steps.unit == "count"


def test_activity_summary_primary_fallback_and_workout_day(session) -> None:
    batch_id = make_analytics_batch(session)
    session.add(
        make_activity_summary(
            batch_id, label="summary-dec1",
            local_date=date(2026, 12, 1),
            active_energy_kcal=500.0, exercise_time_min=45.0, stand_hours=10.0,
        )
    )
    # summary day raw active energy must not be added on top
    add_sample(
        session, batch_id, "active-summary-day", ACTIVE,
        start_utc=local_utc(2026, 12, 1, 9), end_utc=local_utc(2026, 12, 1, 10),
        value_numeric=900, source_name=WATCH5, unit="kcal",
    )
    # no summary: Watch wins over a larger iPhone value
    for label, value in (("active-fallback-1", 60), ("active-fallback-2", 40)):
        add_sample(
            session, batch_id, label, ACTIVE,
            start_utc=local_utc(2026, 12, 2, 9), end_utc=local_utc(2026, 12, 2, 10),
            value_numeric=value, source_name=WATCH5, unit="kcal",
        )
    add_sample(
        session, batch_id, "active-fallback-phone", ACTIVE,
        start_utc=local_utc(2026, 12, 2, 9), end_utc=local_utc(2026, 12, 2, 10),
        value_numeric=500, source_name=PHONE, device_name="iPhone", unit="kcal",
    )
    add_sample(
        session, batch_id, "exercise-fallback-1", EXERCISE,
        start_utc=local_utc(2026, 12, 2, 11), end_utc=local_utc(2026, 12, 2, 11, 1),
        value_numeric=20, source_name=WATCH5, unit="min",
    )
    add_sample(
        session, batch_id, "exercise-fallback-2", EXERCISE,
        start_utc=local_utc(2026, 12, 2, 12), end_utc=local_utc(2026, 12, 2, 12, 1),
        value_numeric=10, source_name=WATCH5, unit="min",
    )
    # A workout just after local midnight must belong to Dec 2.
    session.add(
        make_workout(
            batch_id, label="workout-a",
            start_time_utc=local_utc(2026, 12, 2, 0, 30),
            end_time_utc=local_utc(2026, 12, 2, 1, 0),
            duration_min=30, distance_km=5,
        )
    )
    session.add(
        make_workout(
            batch_id, label="workout-b",
            start_time_utc=local_utc(2026, 12, 2, 8),
            end_time_utc=local_utc(2026, 12, 2, 8, 20),
            duration_min=20, distance_km=3,
        )
    )
    session.flush()
    rebuild_daily_metrics(session)

    assert metric(session, "active_energy", date(2026, 12, 1)).value_sum == 500.0
    assert metric(session, "active_energy", date(2026, 12, 1)).sample_count == 1
    assert metric(session, "active_energy", date(2026, 12, 2)).value_sum == 100.0
    assert metric(session, "active_energy", date(2026, 12, 2)).sample_count == 2
    assert metric(session, "exercise_time", date(2026, 12, 1)).value_sum == 45.0
    assert metric(session, "exercise_time", date(2026, 12, 2)).value_sum == 30.0
    assert metric(session, "stand_hours", date(2026, 12, 1)).value_sum == 10.0
    assert metric(session, "stand_hours", date(2026, 12, 2)) is None
    assert metric(session, "workout_count", date(2026, 12, 1)) is None
    assert metric(session, "workout_count", date(2026, 12, 2)).value_sum == 2.0
    assert metric(session, "workout_duration", date(2026, 12, 2)).value_sum == 50.0
    assert metric(session, "workout_distance", date(2026, 12, 2)).value_sum == 8.0


def test_spo2_scaling_and_rebuild_is_idempotent(session) -> None:
    batch_id = make_analytics_batch(session)
    for label, value in (("spo2-1", 0.95), ("spo2-2", 0.97)):
        add_sample(
            session, batch_id, label, SPO2,
            start_utc=local_utc(2026, 12, 1, 9), end_utc=local_utc(2026, 12, 1, 9, 1),
            value_numeric=value, source_name=WATCH5, unit="%",
        )
    session.flush()
    first = rebuild_daily_metrics(session)
    spo2 = metric(session, "oxygen_saturation", date(2026, 12, 1))
    assert spo2.value_mean == 96.0
    assert spo2.sample_count == 2
    assert spo2.unit == "%"
    assert metric(session, "oxygen_saturation", date(2026, 12, 2)) is None

    second = rebuild_daily_metrics(session)
    assert second.total_rows == first.total_rows
    assert second.per_metric == first.per_metric
    assert metric(session, "oxygen_saturation", date(2026, 12, 1)).sample_count == 2
