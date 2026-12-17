"""Read-only queries for daily metric series, coverage and metric availability."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.analytics.metrics import (
    METRICS,
    MIN_VALID_DAYS,
    WINDOW_DAYS,
    get_metric,
    required_valid_days,
)
from app.models.daily_metric import DailyMetric


@dataclass(slots=True)
class MetricSeries:
    metric: str
    window: str
    start_date: date
    end_date: date
    calendar_days: int
    valid_days: int
    coverage_ratio: float
    sample_count: int
    minimum_valid_days: int
    sufficient: bool
    points: list[DailyMetric]


@dataclass(slots=True)
class MetricAvailability:
    metric: str
    first_date: date | None
    latest_date: date | None
    valid_days: int
    sample_count: int


def _metric_date_bounds(
    session: Session, metric: str
) -> tuple[date | None, date | None]:
    row = session.execute(
        select(func.min(DailyMetric.local_date), func.max(DailyMetric.local_date))
        .where(DailyMetric.metric == metric)
    ).one()
    return row[0], row[1]


def get_series(
    session: Session,
    metric: str,
    window: str,
    *,
    end_date: date | None = None,
) -> MetricSeries | None:
    """Daily points for a trailing window (7/30/90/365) or all history.

    Missing days are absent from ``points``; they are never emitted as zero.
    If a requested end_date is after the metric's latest date it is clamped to
    that latest date so the response does not silently imply future data.
    """

    definition = get_metric(metric)
    if definition is None:
        raise ValueError(f"Unknown metric: {metric}")
    if window not in WINDOW_DAYS:
        raise ValueError(f"Unsupported window: {window}")
    first_date, latest_date = _metric_date_bounds(session, metric)
    if latest_date is None:
        return None
    end = min(end_date, latest_date) if end_date is not None else latest_date
    if window == "all":
        first_available = session.scalar(
            select(func.min(DailyMetric.local_date)).where(
                DailyMetric.metric == metric, DailyMetric.local_date <= end
            )
        )
        if first_available is None:
            return None
        start = first_available
    else:
        days = WINDOW_DAYS[window]
        assert days is not None
        start = end - timedelta(days=days - 1)
    rows = list(
        session.scalars(
            select(DailyMetric)
            .where(
                DailyMetric.metric == metric,
                DailyMetric.local_date >= start,
                DailyMetric.local_date <= end,
            )
            .order_by(DailyMetric.local_date)
        )
    )
    calendar_days = (end - start).days + 1
    valid_days = len(rows)
    sample_count = sum(row.sample_count for row in rows)
    minimum = required_valid_days(metric, window)
    return MetricSeries(
        metric=metric,
        window=window,
        start_date=start,
        end_date=end,
        calendar_days=calendar_days,
        valid_days=valid_days,
        coverage_ratio=(valid_days / calendar_days) if calendar_days else 0.0,
        sample_count=sample_count,
        minimum_valid_days=minimum,
        sufficient=valid_days >= minimum,
        points=rows,
    )


def get_availability(session: Session) -> dict[str, MetricAvailability]:
    rows = session.execute(
        select(
            DailyMetric.metric,
            func.min(DailyMetric.local_date),
            func.max(DailyMetric.local_date),
            func.count(DailyMetric.id),
            func.coalesce(func.sum(DailyMetric.sample_count), 0),
        ).group_by(DailyMetric.metric)
    ).all()
    found = {
        metric: MetricAvailability(
            metric=metric,
            first_date=first,
            latest_date=latest,
            valid_days=int(count),
            sample_count=int(sample_count),
        )
        for metric, first, latest, count, sample_count in rows
    }
    # Keep the registry order and include known metrics with no rows yet.
    result: dict[str, MetricAvailability] = {}
    for key in METRICS:
        if key in found:
            result[key] = found[key]
        else:
            result[key] = MetricAvailability(key, None, None, 0, 0)
    return result


__all__ = ["MetricSeries", "MetricAvailability", "get_series", "get_availability", "MIN_VALID_DAYS"]
