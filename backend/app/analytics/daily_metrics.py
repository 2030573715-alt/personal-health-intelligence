"""Phase 4 daily aggregation from standardized HealthKit records.

All functions here are deterministic: the same source rows produce the same
daily rows.  Missing days are simply absent; no zero filling is performed.
"""

from __future__ import annotations

import math
import statistics
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.analytics.metrics import (
    DAILY_ALGORITHM_VERSION,
    METRICS,
    OTHER,
    PHONE,
    WATCH,
    MetricDefinition,
)
from app.models.activity_summary import ActivitySummary
from app.models.daily_metric import DailyMetric
from app.models.health_sample import HealthSample
from app.models.mixins import utcnow
from app.models.workout import Workout

SHANGHAI = ZoneInfo("Asia/Shanghai")

# (metric key, HealthKit type, value scale)
POINT_METRICS: tuple[tuple[str, str, float], ...] = (
    ("heart_rate", "HKQuantityTypeIdentifierHeartRate", 1.0),
    ("resting_heart_rate", "HKQuantityTypeIdentifierRestingHeartRate", 1.0),
    ("hrv_sdnn", "HKQuantityTypeIdentifierHeartRateVariabilitySDNN", 1.0),
    ("vo2max", "HKQuantityTypeIdentifierVO2Max", 1.0),
    ("oxygen_saturation", "HKQuantityTypeIdentifierOxygenSaturation", 100.0),
    ("respiratory_rate", "HKQuantityTypeIdentifierRespiratoryRate", 1.0),
    ("walking_speed", "HKQuantityTypeIdentifierWalkingSpeed", 1.0),
    ("environmental_audio", "HKQuantityTypeIdentifierEnvironmentalAudioExposure", 1.0),
    ("headphone_audio", "HKQuantityTypeIdentifierHeadphoneAudioExposure", 1.0),
    ("wrist_temperature", "HKQuantityTypeIdentifierAppleSleepingWristTemperature", 1.0),
    (
        "sleeping_breathing_disturbances",
        "HKQuantityTypeIdentifierAppleSleepingBreathingDisturbances",
        1.0,
    ),
)

SLEEP_TYPE = "HKCategoryTypeIdentifierSleepAnalysis"
STEP_TYPE = "HKQuantityTypeIdentifierStepCount"
ACTIVE_ENERGY_TYPE = "HKQuantityTypeIdentifierActiveEnergyBurned"
EXERCISE_TIME_TYPE = "HKQuantityTypeIdentifierAppleExerciseTime"

SLEEP_CATEGORIES = {
    "HKCategoryValueSleepAnalysisAsleepCore": "sleep_core",
    "HKCategoryValueSleepAnalysisAsleepDeep": "sleep_deep",
    "HKCategoryValueSleepAnalysisAsleepREM": "sleep_rem",
    "HKCategoryValueSleepAnalysisAsleepUnspecified": None,
    "HKCategoryValueSleepAnalysisAwake": "sleep_awake",
    "HKCategoryValueSleepAnalysisInBed": "sleep_inbed",
}
ASLEEP_CATEGORIES = {
    "HKCategoryValueSleepAnalysisAsleepCore",
    "HKCategoryValueSleepAnalysisAsleepDeep",
    "HKCategoryValueSleepAnalysisAsleepREM",
    "HKCategoryValueSleepAnalysisAsleepUnspecified",
}
SLEEP_METRIC_CATEGORIES: dict[str, set[str]] = {
    "sleep_total": ASLEEP_CATEGORIES,
    "sleep_core": {"HKCategoryValueSleepAnalysisAsleepCore"},
    "sleep_deep": {"HKCategoryValueSleepAnalysisAsleepDeep"},
    "sleep_rem": {"HKCategoryValueSleepAnalysisAsleepREM"},
    "sleep_awake": {"HKCategoryValueSleepAnalysisAwake"},
    "sleep_inbed": {"HKCategoryValueSleepAnalysisInBed"},
}


@dataclass(slots=True)
class DailyRebuildResult:
    total_rows: int
    per_metric: dict[str, int]


def source_group(source_name: str | None, device_name: str | None = None) -> int:
    """Classify a source for per-day primary-source selection (S5/S11 merged)."""

    source = (source_name or "").lower()
    device = (device_name or "").lower()
    if "iwatch" in source or "watch" in source or "apple watch" in device:
        return WATCH
    if "iphone" in source or "iphone" in device:
        return PHONE
    return OTHER


def _as_utc_naive(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value
    return value.astimezone(timezone.utc).replace(tzinfo=None)


def _source_value_groups(session: Session, type_id: str):
    statement = select(
        HealthSample.local_date,
        HealthSample.source_name,
        HealthSample.device_name,
        HealthSample.value_numeric,
    ).where(
        HealthSample.sample_type == type_id,
        HealthSample.value_numeric.is_not(None),
    )
    for local_date, source_name, device_name, value in session.execute(statement):
        if value is None or not math.isfinite(float(value)):
            continue
        yield local_date, source_group(source_name, device_name), float(value)


class _Builder:
    def __init__(self, computed_at: datetime) -> None:
        self.computed_at = computed_at
        self.rows: dict[tuple[date, str], DailyMetric] = {}

    def add(
        self,
        local_date: date,
        metric: str,
        *,
        sample_count: int,
        value_mean: float | None = None,
        value_median: float | None = None,
        value_min: float | None = None,
        value_max: float | None = None,
        value_sum: float | None = None,
    ) -> None:
        key = (local_date, metric)
        if key in self.rows:
            raise RuntimeError(f"duplicate daily metric {key}")
        definition = METRICS[metric]
        self.rows[key] = DailyMetric(
            local_date=local_date,
            metric=metric,
            value_mean=value_mean,
            value_median=value_median,
            value_min=value_min,
            value_max=value_max,
            value_sum=value_sum,
            sample_count=sample_count,
            unit=definition.unit,
            algorithm_version=DAILY_ALGORITHM_VERSION,
            computed_at=self.computed_at,
        )


def _point_metrics(session: Session, builder: _Builder) -> None:
    for key, type_id, scale in POINT_METRICS:
        definition: MetricDefinition = METRICS[key]
        by_day: dict[date, dict[int, list[float]]] = defaultdict(lambda: defaultdict(list))
        for local_date, group, value in _source_value_groups(session, type_id):
            by_day[local_date][group].append(value)
        for local_date, groups in by_day.items():
            selected: list[float] | None = None
            for group in definition.source_preference:
                if groups.get(group):
                    selected = [value * scale for value in groups[group]]
                    break
            if not selected:
                continue
            mean = sum(selected) / len(selected)
            builder.add(
                local_date,
                key,
                sample_count=len(selected),
                value_mean=mean,
                value_median=float(statistics.median(selected)),
                value_min=min(selected),
                value_max=max(selected),
            )


def _sleep_metrics(session: Session, builder: _Builder) -> None:
    statement = select(
        HealthSample.start_time_utc,
        HealthSample.end_time_utc,
        HealthSample.value_text,
        HealthSample.source_name,
        HealthSample.device_name,
        HealthSample.original_tz_offset_minutes,
    ).where(HealthSample.sample_type == SLEEP_TYPE, HealthSample.value_text.is_not(None))
    # night date -> group -> category -> [minutes, segment count]
    nights: dict[date, dict[int, dict[str, list[float]]]] = defaultdict(
        lambda: defaultdict(lambda: defaultdict(lambda: [0.0, 0.0]))
    )
    for start, end, category, source_name, device_name, offset in session.execute(statement):
        if category not in SLEEP_CATEGORIES:
            continue
        duration = (_as_utc_naive(end) - _as_utc_naive(start)).total_seconds() / 60
        if duration <= 0:
            continue
        local_end = _as_utc_naive(end) + timedelta(minutes=offset if offset is not None else 480)
        night = local_end.date()
        bucket = nights[night][source_group(source_name, device_name)][category]
        bucket[0] += duration
        bucket[1] += 1
    for night, groups in nights.items():
        for metric, categories in SLEEP_METRIC_CATEGORIES.items():
            for group in (WATCH, PHONE, OTHER):
                group_bucket = groups.get(group, {})
                relevant = [group_bucket[c] for c in categories if c in group_bucket]
                if not relevant:
                    continue
                builder.add(
                    night,
                    metric,
                    sample_count=sum(int(item[1]) for item in relevant),
                    value_sum=round(sum(item[0] for item in relevant), 3),
                )
                break


def _minute_pieces(local_start: datetime, local_end: datetime):
    """Yield (minute_floor, fraction_of_record) for an interval."""

    if local_end < local_start:
        return
    if local_end == local_start:
        yield local_start.replace(second=0, microsecond=0), 1.0
        return
    total_seconds = (local_end - local_start).total_seconds()
    if total_seconds <= 0:
        return
    cursor = local_start.replace(second=0, microsecond=0)
    while cursor < local_end:
        nxt = cursor + timedelta(minutes=1)
        overlap = (min(local_end, nxt) - max(local_start, cursor)).total_seconds()
        if overlap > 0:
            yield cursor, overlap / total_seconds
        cursor = nxt


def _step_metrics(session: Session, builder: _Builder) -> None:
    """Merge step intervals by per-minute source priority.

    Each record's value is apportioned by duration over the local-minute
    buckets it overlaps.  In each minute only the highest-priority source group
    (Watch > iPhone > other) contributes.  Sample count counts original records
    that contributed at least one selected minute portion.
    """

    statement = select(
        HealthSample.id,
        HealthSample.start_time_utc,
        HealthSample.end_time_utc,
        HealthSample.value_numeric,
        HealthSample.source_name,
        HealthSample.device_name,
        HealthSample.original_tz_offset_minutes,
    ).where(
        HealthSample.sample_type == STEP_TYPE,
        HealthSample.value_numeric.is_not(None),
    )
    rows = list(session.execute(statement))
    minute_totals: dict[datetime, dict[int, float]] = defaultdict(lambda: defaultdict(float))
    prepared: list[tuple[int, datetime, datetime, float, int]] = []
    for sample_id, start, end, value, source_name, device_name, offset in rows:
        if value is None or not math.isfinite(float(value)) or float(value) < 0:
            continue
        value = float(value)
        offset_minutes = offset if offset is not None else 480
        local_start = _as_utc_naive(start) + timedelta(minutes=offset_minutes)
        local_end = _as_utc_naive(end) + timedelta(minutes=offset_minutes)
        group = source_group(source_name, device_name)
        prepared.append((sample_id, local_start, local_end, value, group))
        for minute, fraction in _minute_pieces(local_start, local_end):
            minute_totals[minute][group] += value * fraction

    chosen: dict[datetime, int] = {}
    daily_total: dict[date, float] = defaultdict(float)
    for minute, totals in minute_totals.items():
        group = max(totals)
        chosen[minute] = group
        daily_total[minute.date()] += totals[group]

    used_ids: dict[date, set[int]] = defaultdict(set)
    for sample_id, local_start, local_end, _value, group in prepared:
        selected_dates: set[date] = set()
        for minute, _fraction in _minute_pieces(local_start, local_end):
            if chosen.get(minute) == group:
                selected_dates.add(minute.date())
        for selected_date in selected_dates:
            used_ids[selected_date].add(sample_id)

    for local_date, total in daily_total.items():
        builder.add(
            local_date,
            "steps",
            sample_count=len(used_ids.get(local_date, ())),
            value_sum=round(total, 3),
        )


def _summary_metrics(session: Session, builder: _Builder) -> None:
    statements = select(
        ActivitySummary.local_date,
        ActivitySummary.active_energy_kcal,
        ActivitySummary.exercise_time_min,
        ActivitySummary.stand_hours,
    )
    values: dict[str, dict[date, list[float]]] = {
        "active_energy": defaultdict(list),
        "exercise_time": defaultdict(list),
        "stand_hours": defaultdict(list),
    }
    for local_date, active, exercise, stand in session.execute(statements):
        if active is not None:
            values["active_energy"][local_date].append(float(active))
        if exercise is not None:
            values["exercise_time"][local_date].append(float(exercise))
        if stand is not None:
            values["stand_hours"][local_date].append(float(stand))
    for key, by_day in values.items():
        for local_date, day_values in by_day.items():
            builder.add(
                local_date,
                key,
                sample_count=len(day_values),
                value_sum=sum(day_values),
            )
    # Fallback raw records only for dates without a usable summary value.
    for key, type_id in (
        ("active_energy", ACTIVE_ENERGY_TYPE),
        ("exercise_time", EXERCISE_TIME_TYPE),
    ):
        skip_dates = set(values[key])
        definition = METRICS[key]
        grouped: dict[date, dict[int, list[float]]] = defaultdict(lambda: defaultdict(list))
        for local_date, group, value in _source_value_groups(session, type_id):
            if local_date in skip_dates:
                continue
            grouped[local_date][group].append(value)
        for local_date, groups in grouped.items():
            for group in definition.source_preference:
                selected = groups.get(group)
                if selected:
                    builder.add(
                        local_date,
                        key,
                        sample_count=len(selected),
                        value_sum=sum(selected),
                    )
                    break


def _workout_metrics(session: Session, builder: _Builder) -> None:
    statement = select(Workout.start_time_utc, Workout.duration_min, Workout.distance_km)
    days: dict[date, dict[str, float]] = defaultdict(
        lambda: {"count": 0.0, "duration": 0.0, "duration_count": 0.0,
                 "distance": 0.0, "distance_count": 0.0}
    )
    for start, duration, distance in session.execute(statement):
        start_utc = _as_utc_naive(start)
        local_date = start_utc.replace(tzinfo=timezone.utc).astimezone(SHANGHAI).date()
        bucket = days[local_date]
        bucket["count"] += 1
        if duration is not None:
            bucket["duration"] += float(duration)
            bucket["duration_count"] += 1
        if distance is not None:
            bucket["distance"] += float(distance)
            bucket["distance_count"] += 1
    for local_date, bucket in days.items():
        builder.add(
            local_date, "workout_count", sample_count=int(bucket["count"]),
            value_sum=bucket["count"],
        )
        if bucket["duration_count"]:
            builder.add(
                local_date, "workout_duration", sample_count=int(bucket["duration_count"]),
                value_sum=bucket["duration"],
            )
        if bucket["distance_count"]:
            builder.add(
                local_date, "workout_distance", sample_count=int(bucket["distance_count"]),
                value_sum=bucket["distance"],
            )


def rebuild_daily_metrics(session: Session) -> DailyRebuildResult:
    """Replace daily_metrics with a fresh recomputation (caller commits)."""

    session.execute(delete(DailyMetric))
    builder = _Builder(utcnow())
    _point_metrics(session, builder)
    _sleep_metrics(session, builder)
    _step_metrics(session, builder)
    _summary_metrics(session, builder)
    _workout_metrics(session, builder)
    rows = list(builder.rows.values())
    session.add_all(rows)
    session.flush()
    counts: dict[str, int] = defaultdict(int)
    for row in rows:
        counts[row.metric] += 1
    return DailyRebuildResult(total_rows=len(rows), per_metric=dict(sorted(counts.items())))
