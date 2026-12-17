from __future__ import annotations

from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.analytics.assessment_rules import ASSESSMENT_RULES
from app.analytics.assessments import latest_metric_assessment
from app.analytics.baselines import baseline_window_label, list_baselines
from app.analytics.metrics import (
    BASELINE_ALGORITHM_VERSION,
    BASELINE_WINDOWS,
    DAILY_ALGORITHM_VERSION,
    METRICS,
    WINDOW_DAYS,
    get_metric,
    required_valid_days,
)
from app.analytics.queries import get_availability, get_series
from app.db.session import get_db
from app.models.daily_metric import DailyMetric
from app.schemas.assessments import AssessmentOut
from app.schemas.metrics import (
    HealthBaselineOut,
    MetricBaselineList,
    MetricDefinitionOut,
    MetricListResponse,
    MetricPointOut,
    MetricSeriesResponse,
)

router = APIRouter(prefix="/metrics", tags=["metrics"])

Window = Literal["7", "30", "90", "365", "all"]


def _point(row: DailyMetric, value_field: str) -> MetricPointOut:
    return MetricPointOut(
        local_date=row.local_date,
        value=getattr(row, value_field),
        value_mean=row.value_mean,
        value_median=row.value_median,
        value_min=row.value_min,
        value_max=row.value_max,
        value_sum=row.value_sum,
        sample_count=row.sample_count,
        unit=row.unit,
        algorithm_version=row.algorithm_version,
        computed_at=row.computed_at,
    )


@router.get("", response_model=MetricListResponse)
def list_metrics(session: Session = Depends(get_db)) -> MetricListResponse:
    availability = get_availability(session)
    items: list[MetricDefinitionOut] = []
    for key, definition in METRICS.items():
        available = availability[key]
        rule = ASSESSMENT_RULES[key]
        items.append(
            MetricDefinitionOut(
                key=key,
                label=definition.label,
                unit=definition.unit,
                value_field=definition.value_field,
                aggregation=definition.aggregation,
                description=definition.description,
                is_core=definition.is_core,
                direction=rule.direction,
                target_low=rule.target_low,
                target_high=rule.target_high,
                plausible_min=definition.plausible_min,
                plausible_max=definition.plausible_max,
                minimum_valid_days={
                    window: required_valid_days(key, window) for window in WINDOW_DAYS
                },
                available=available.valid_days > 0,
                first_date=available.first_date,
                latest_date=available.latest_date,
                valid_days=available.valid_days,
                sample_count=available.sample_count,
            )
        )
    return MetricListResponse(
        daily_algorithm_version=DAILY_ALGORITHM_VERSION,
        baseline_algorithm_version=BASELINE_ALGORITHM_VERSION,
        total=len(items),
        items=items,
    )


@router.get("/{metric}/series", response_model=MetricSeriesResponse)
def metric_series(
    metric: str,
    window: Window = "30",
    end_date: date | None = Query(None),
    session: Session = Depends(get_db),
) -> MetricSeriesResponse:
    definition = get_metric(metric)
    if definition is None:
        raise HTTPException(status_code=404, detail=f"Unknown metric: {metric}")
    result = get_series(session, metric, window, end_date=end_date)
    if result is None:
        raise HTTPException(status_code=404, detail=f"No daily data for metric: {metric}")
    return MetricSeriesResponse(
        metric=definition.key,
        label=definition.label,
        unit=definition.unit,
        value_field=definition.value_field,
        window=window,
        start_date=result.start_date,
        end_date=result.end_date,
        window_days=(result.end_date - result.start_date).days + 1,
        calendar_days=result.calendar_days,
        valid_days=result.valid_days,
        coverage_ratio=result.coverage_ratio,
        sample_count=result.sample_count,
        minimum_valid_days=result.minimum_valid_days,
        sufficient=result.sufficient,
        daily_algorithm_version=DAILY_ALGORITHM_VERSION,
        points=[_point(row, definition.value_field) for row in result.points],
    )


@router.get("/{metric}/baselines", response_model=MetricBaselineList)
def metric_baselines(metric: str, session: Session = Depends(get_db)) -> MetricBaselineList:
    definition = get_metric(metric)
    if definition is None:
        raise HTTPException(status_code=404, detail=f"Unknown metric: {metric}")
    items: list[HealthBaselineOut] = []
    rows = list_baselines(session, metric)
    rows.sort(key=lambda row: BASELINE_WINDOWS.index(baseline_window_label(row.window_days)))
    for row in rows:
        window = baseline_window_label(row.window_days)
        items.append(
            HealthBaselineOut(
                metric=row.metric,
                window=window,
                window_start=row.window_start,
                window_end=row.window_end,
                window_days=row.window_days,
                center_value=row.center_value,
                dispersion_low=row.dispersion_low,
                dispersion_high=row.dispersion_high,
                unit=row.unit,
                sample_count=row.sample_count,
                valid_day_count=row.valid_day_count,
                minimum_valid_days=required_valid_days(metric, window),
                sufficient=row.center_value is not None,
                algorithm_version=row.algorithm_version,
                computed_at=row.computed_at,
            )
        )
    return MetricBaselineList(
        metric=definition.key,
        label=definition.label,
        unit=definition.unit,
        items=items,
    )


@router.get("/{metric}/trend", response_model=AssessmentOut)
def metric_trend(
    metric: str,
    window: Window = "30",
    session: Session = Depends(get_db),
) -> AssessmentOut:
    """Return the latest windowed trend assessment for one metric."""

    definition = get_metric(metric)
    if definition is None:
        raise HTTPException(status_code=404, detail=f"Unknown metric: {metric}")
    if window not in ("7", "30", "90", "365"):
        raise HTTPException(status_code=400, detail="Trend requires a 7/30/90/365-day window")
    row = latest_metric_assessment(session, metric, window)
    if row is None:
        raise HTTPException(status_code=404, detail=f"No trend assessment for metric: {metric}")
    return AssessmentOut.model_validate(row)
