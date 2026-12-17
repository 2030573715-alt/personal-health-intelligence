from __future__ import annotations

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict


class AssessmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    dimension: str
    metric: str | None
    period_start: date
    period_end: date
    current_period_value: float | None
    reference_period_value: float | None
    trend_label: str
    deviation: float | None
    data_sufficiency: str
    rule_version: str
    evidence_json: dict[str, Any]


class MetricAssessmentSummary(BaseModel):
    metric: str
    dimension: str | None
    label: str
    data_sufficiency: str
    deviation: float | None
    current_period_value: float | None
    reference_period_value: float | None
    unit: str | None


class TopChangeOut(BaseModel):
    metric: str
    label: str
    deviation: float | None
    current_period_value: float | None
    reference_period_value: float | None
    unit: str | None


class DimensionSummaryOut(BaseModel):
    dimension: str
    label: str
    trend_label: str
    status: str
    status_label: str
    data_sufficiency: str
    summary: str
    label_counts: dict[str, int]
    attention_metrics: list[str]
    insufficient_metrics: list[str]


class AssessmentOverviewOut(BaseModel):
    window: str
    period_start: date
    period_end: date
    rule_version: str
    overall_status: str
    overall_status_label: str
    overall_trend_label: str
    summary: str
    top_changes: list[TopChangeOut]
    dimensions: list[DimensionSummaryOut]
    metric_results: list[MetricAssessmentSummary]
    data_quality: dict[str, Any]
    caveats: list[str]


class DimensionDetailOut(BaseModel):
    dimension: str
    label: str
    window: str
    period_start: date
    period_end: date
    trend_label: str
    status: str
    status_label: str
    data_sufficiency: str
    summary: str
    label_counts: dict[str, int]
    attention_metrics: list[str]
    insufficient_metrics: list[str]
    members: list[AssessmentOut]
    evidence_json: dict[str, Any]
