"""Personal baseline calculation (Phase 4).

The baseline is deliberately simple and deterministic: the median of one value
per valid day, with the 25th/75th percentiles as the dispersion band.  No
population norm or AI model is involved.  Sample count is recorded for
transparency but does not weight the daily values.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from math import floor

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.analytics.metrics import (
    BASELINE_ALGORITHM_VERSION,
    BASELINE_WINDOWS,
    METRICS,
    WINDOW_DAYS,
    get_metric,
    is_plausible,
    required_valid_days,
)
from app.models.daily_metric import DailyMetric
from app.models.health_baseline import HealthBaseline
from app.models.mixins import utcnow


@dataclass(slots=True)
class BaselineComputation:
    metric: str
    window: str
    window_start: date
    window_end: date
    window_days: int
    unit: str
    center_value: float | None
    dispersion_low: float | None
    dispersion_high: float | None
    sample_count: int
    valid_day_count: int
    minimum_valid_days: int
    sufficient: bool
    excluded_day_count: int = 0
    algorithm_version: str = BASELINE_ALGORITHM_VERSION


@dataclass(slots=True)
class BaselineRebuildResult:
    total_rows: int
    sufficient_rows: int
    insufficient_rows: int
    per_metric: dict[str, dict[str, int]]


def _percentile(sorted_values: list[float], fraction: float) -> float | None:
    """Linear-interpolation percentile, deterministic and numpy-free."""

    if not sorted_values:
        return None
    if len(sorted_values) == 1:
        return float(sorted_values[0])
    position = (len(sorted_values) - 1) * fraction
    lower = floor(position)
    upper = min(lower + 1, len(sorted_values) - 1)
    weight = position - lower
    return float(sorted_values[lower] * (1 - weight) + sorted_values[upper] * weight)


def _resolve_window(
    session: Session, metric: str, window: str, end_date: date | None
) -> tuple[date, date] | None:
    values = list(
        session.query(DailyMetric.local_date)
        .filter(DailyMetric.metric == metric)
        .order_by(DailyMetric.local_date)
    )
    if not values:
        return None
    dates = [row[0] for row in values]
    if end_date is not None:
        dates = [d for d in dates if d <= end_date]
        if not dates:
            return None
    end = end_date or dates[-1]
    if window == "all":
        start = dates[0]
    else:
        start = end - timedelta(days=(WINDOW_DAYS[window] or 1) - 1)
    return start, end


def compute_baseline(
    session: Session,
    metric: str,
    window: str,
    *,
    end_date: date | None = None,
) -> BaselineComputation | None:
    """Compute one metric/window baseline from daily_metrics.

    Rows with null values, zero samples, or values outside the documented
    plausibility range are excluded from both value statistics and valid-day
    counts.  If valid days are below the threshold, center/dispersion are None
    (the row still carries counts so consumers can show insufficient_data).
    """

    if window not in BASELINE_WINDOWS:
        raise ValueError(f"Unsupported baseline window: {window}")
    definition = get_metric(metric)
    if definition is None:
        raise ValueError(f"Unknown metric: {metric}")
    resolved = _resolve_window(session, metric, window, end_date)
    if resolved is None:
        return None
    start, end = resolved

    rows = list(
        session.query(DailyMetric)
        .filter(
            DailyMetric.metric == metric,
            DailyMetric.local_date >= start,
            DailyMetric.local_date <= end,
        )
        .order_by(DailyMetric.local_date)
    )
    values: list[float] = []
    sample_count = 0
    excluded = 0
    for row in rows:
        value = getattr(row, definition.value_field)
        if value is None or row.sample_count <= 0 or not is_plausible(definition, value):
            excluded += 1
            continue
        values.append(float(value))
        sample_count += int(row.sample_count)
    values.sort()
    minimum = required_valid_days(metric, window)
    sufficient = len(values) >= minimum
    center = _percentile(values, 0.5) if sufficient else None
    low = _percentile(values, 0.25) if sufficient else None
    high = _percentile(values, 0.75) if sufficient else None
    computed_end = end
    # A baseline row's window is the calendar window asked for.  For all
    # history it begins on the metric's first daily date.
    window_days = (computed_end - start).days + 1
    return BaselineComputation(
        metric=metric,
        window=window,
        window_start=start,
        window_end=computed_end,
        window_days=window_days,
        unit=definition.unit,
        center_value=center,
        dispersion_low=low,
        dispersion_high=high,
        sample_count=sample_count,
        valid_day_count=len(values),
        minimum_valid_days=minimum,
        sufficient=sufficient,
        excluded_day_count=excluded,
    )


def baseline_window_label(window_days: int) -> str:
    if window_days in (30, 90, 365):
        return str(window_days)
    return "all"


def baseline_sufficient(row: HealthBaseline) -> bool:
    return row.center_value is not None


def rebuild_baselines(session: Session) -> BaselineRebuildResult:
    """Rebuild current-version snapshot baselines for all metrics/windows."""

    session.execute(
        delete(HealthBaseline).where(
            HealthBaseline.algorithm_version == BASELINE_ALGORITHM_VERSION
        )
    )
    rows: list[HealthBaseline] = []
    stats: dict[str, dict[str, int]] = {}
    seen_windows: set[tuple[str, date, date]] = set()
    for metric in METRICS:
        metric_stats = {"total": 0, "sufficient": 0, "insufficient": 0}
        for window in BASELINE_WINDOWS:
            result = compute_baseline(session, metric, window)
            if result is None:
                continue
            key = (metric, result.window_start, result.window_end)
            if key in seen_windows:
                # e.g. all-history happens to span exactly 365 days.
                continue
            seen_windows.add(key)
            rows.append(
                HealthBaseline(
                    metric=metric,
                    window_start=result.window_start,
                    window_end=result.window_end,
                    window_days=result.window_days,
                    center_value=result.center_value,
                    dispersion_low=result.dispersion_low,
                    dispersion_high=result.dispersion_high,
                    unit=result.unit,
                    sample_count=result.sample_count,
                    valid_day_count=result.valid_day_count,
                    algorithm_version=BASELINE_ALGORITHM_VERSION,
                    computed_at=utcnow(),
                )
            )
            metric_stats["total"] += 1
            if result.sufficient:
                metric_stats["sufficient"] += 1
            else:
                metric_stats["insufficient"] += 1
        if metric_stats["total"]:
            stats[metric] = metric_stats
    session.add_all(rows)
    session.flush()
    return BaselineRebuildResult(
        total_rows=len(rows),
        sufficient_rows=sum(v["sufficient"] for v in stats.values()),
        insufficient_rows=sum(v["insufficient"] for v in stats.values()),
        per_metric=stats,
    )


def list_baselines(session: Session, metric: str) -> list[HealthBaseline]:
    return list(
        session.query(HealthBaseline)
        .filter(HealthBaseline.metric == metric)
        .order_by(HealthBaseline.window_days, HealthBaseline.id)
    )
