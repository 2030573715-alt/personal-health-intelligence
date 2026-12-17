from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.ai.validation import AIAnswer
from app.db.session import get_db
from app.models.health_insight import HealthInsight
from app.schemas.ai import (
    HealthInsightDetailOut,
    HealthInsightListOut,
    HealthInsightSummaryOut,
)

router = APIRouter(prefix="/insights", tags=["insights"])
InsightStatus = Literal["draft", "success", "failed", "stale"]


def _summary(row: HealthInsight) -> HealthInsightSummaryOut:
    return HealthInsightSummaryOut.model_validate(row)


@router.get("", response_model=HealthInsightListOut)
def list_insights(
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
    status: Annotated[InsightStatus | None, Query()] = None,
    session: Session = Depends(get_db),
) -> HealthInsightListOut:
    statement = select(HealthInsight)
    count_statement = select(func.count(HealthInsight.id))
    if status is not None:
        statement = statement.where(HealthInsight.status == status)
        count_statement = count_statement.where(HealthInsight.status == status)
    rows = list(
        session.scalars(
            statement.order_by(HealthInsight.id.desc()).offset(offset).limit(limit)
        )
    )
    total = session.scalar(count_statement) or 0
    return HealthInsightListOut(
        items=[_summary(row) for row in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{insight_id}", response_model=HealthInsightDetailOut)
def get_insight(insight_id: int, session: Session = Depends(get_db)) -> HealthInsightDetailOut:
    row = session.get(HealthInsight, insight_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Insight not found")
    evidence = row.evidence_json or {}
    structured = evidence.get("structured_answer")
    return HealthInsightDetailOut(
        **_summary(row).model_dump(),
        structured_answer=AIAnswer.model_validate(structured) if structured else None,
        evidence_json=evidence,
    )
