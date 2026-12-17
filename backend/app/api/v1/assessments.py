from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.analytics.assessment_rules import DIMENSION_BY_CODE, DIMENSION_DEFS, OVERALL_DIMENSION_CODE
from app.analytics.assessments import (
    latest_dimension_assessment,
    latest_snapshot,
)
from app.db.session import get_db
from app.schemas.assessments import (
    AssessmentOut,
    AssessmentOverviewOut,
    DimensionDetailOut,
    DimensionSummaryOut,
    MetricAssessmentSummary,
    TopChangeOut,
)

router = APIRouter(prefix="/assessments", tags=["assessments"])
TrendWindow = Literal["7", "30", "90", "365"]


def _metric_summary(row) -> MetricAssessmentSummary:
    return MetricAssessmentSummary(
        metric=row.metric,
        dimension=row.dimension,
        label=row.trend_label,
        data_sufficiency=row.data_sufficiency,
        deviation=row.deviation,
        current_period_value=row.current_period_value,
        reference_period_value=row.reference_period_value,
        unit=row.evidence_json.get("unit"),
    )


@router.get("/overview", response_model=AssessmentOverviewOut)
def overview(window: TrendWindow = "30", session: Session = Depends(get_db)) -> AssessmentOverviewOut:
    overall, dimensions, metrics = latest_snapshot(session, window)
    if overall is None:
        raise HTTPException(status_code=404, detail="No assessment snapshot; run the assessment rebuild")
    evidence = overall.evidence_json
    by_dimension = {row.dimension: row for row in dimensions}
    dimension_items = []
    for definition in DIMENSION_DEFS:
        row = by_dimension.get(definition.code)
        if row is None:
            continue
        info = row.evidence_json
        dimension_items.append(
            DimensionSummaryOut(
                dimension=definition.code,
                label=definition.label,
                trend_label=row.trend_label,
                status=info.get("status", "stable"),
                status_label=info.get("status_label", ""),
                data_sufficiency=row.data_sufficiency,
                summary=info.get("summary", ""),
                label_counts=info.get("label_counts", {}),
                attention_metrics=info.get("attention_metrics", []),
                insufficient_metrics=info.get("insufficient_metrics", []),
            )
        )
    return AssessmentOverviewOut(
        window=window,
        period_start=overall.period_start,
        period_end=overall.period_end,
        rule_version=overall.rule_version,
        overall_status=evidence.get("overall_status", "insufficient_data"),
        overall_status_label=evidence.get("overall_status_label", ""),
        overall_trend_label=overall.trend_label,
        summary=evidence.get("summary", ""),
        top_changes=[TopChangeOut(**item) for item in evidence.get("top_changes", [])],
        dimensions=dimension_items,
        metric_results=[_metric_summary(row) for row in metrics],
        data_quality=evidence.get("data_quality", {}),
        caveats=evidence.get("caveats", []),
    )


@router.get("/{dimension}", response_model=DimensionDetailOut)
def dimension_detail(
    dimension: str,
    window: TrendWindow = "30",
    session: Session = Depends(get_db),
) -> DimensionDetailOut:
    overall, dimensions, metrics = latest_snapshot(session, window)
    if overall is None:
        raise HTTPException(status_code=404, detail="No assessment snapshot; run the assessment rebuild")
    if dimension == OVERALL_DIMENSION_CODE:
        selected = overall
        members = metrics
        evidence = overall.evidence_json
        label = "综合状态"
        status = evidence.get("overall_status", "insufficient_data")
        status_label = evidence.get("overall_status_label", "")
    else:
        if dimension not in DIMENSION_BY_CODE:
            raise HTTPException(status_code=404, detail=f"Unknown dimension: {dimension}")
        selected, members = latest_dimension_assessment(session, dimension, window)
        if selected is None:
            raise HTTPException(status_code=404, detail=f"No assessment for dimension: {dimension}")
        evidence = selected.evidence_json
        label = evidence.get("dimension_label", DIMENSION_BY_CODE[dimension].label)
        status = evidence.get("status", "stable")
        status_label = evidence.get("status_label", "")
    return DimensionDetailOut(
        dimension=selected.dimension,
        label=label,
        window=window,
        period_start=selected.period_start,
        period_end=selected.period_end,
        trend_label=selected.trend_label,
        status=status,
        status_label=status_label,
        data_sufficiency=selected.data_sufficiency,
        summary=evidence.get("summary", ""),
        label_counts=evidence.get("label_counts", {}),
        attention_metrics=evidence.get("attention_metrics", []),
        insufficient_metrics=evidence.get("insufficient_metrics", []),
        members=[AssessmentOut.model_validate(row) for row in members],
        evidence_json=evidence,
    )
