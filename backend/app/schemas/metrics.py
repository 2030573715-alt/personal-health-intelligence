from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict


class MetricDefinitionOut(BaseModel):
    key: str
    label: str
    unit: str
    value_field: str
    aggregation: str
    description: str
    is_core: bool
    direction: str
    target_low: float | None
    target_high: float | None
    plausible_min: float
    plausible_max: float
    minimum_valid_days: dict[str, int]
    available: bool
    first_date: date | None
    latest_date: date | None
    valid_days: int
    sample_count: int


class MetricListResponse(BaseModel):
    daily_algorithm_version: str
    baseline_algorithm_version: str
    total: int
    items: list[MetricDefinitionOut]


class MetricPointOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    local_date: date
    value: float | None
    value_mean: float | None
    value_median: float | None
    value_min: float | None
    value_max: float | None
    value_sum: float | None
    sample_count: int
    unit: str | None
    algorithm_version: str
    computed_at: datetime


class MetricSeriesResponse(BaseModel):
    metric: str
    label: str
    unit: str
    value_field: str
    window: str
    start_date: date
    end_date: date
    window_days: int
    calendar_days: int
    valid_days: int
    coverage_ratio: float
    sample_count: int
    minimum_valid_days: int
    sufficient: bool
    daily_algorithm_version: str
    points: list[MetricPointOut]


class HealthBaselineOut(BaseModel):
    metric: str
    window: str
    window_start: date
    window_end: date
    window_days: int
    center_value: float | None
    dispersion_low: float | None
    dispersion_high: float | None
    unit: str | None
    sample_count: int
    valid_day_count: int
    minimum_valid_days: int
    sufficient: bool
    algorithm_version: str
    computed_at: datetime


class MetricBaselineList(BaseModel):
    metric: str
    label: str
    unit: str
    items: list[HealthBaselineOut]
