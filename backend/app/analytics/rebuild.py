"""One-call deterministic analytics rebuild used by the HTTP API."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.analytics.assessments import rebuild_assessments
from app.analytics.baselines import rebuild_baselines
from app.analytics.daily_metrics import rebuild_daily_metrics
from app.analytics.scoring.engine import rebuild_scoring


def rebuild_analytics(session: Session) -> dict[str, Any]:
    """Rebuild daily metrics, baselines, legacy assessments and V3 scoring.

    Callers own the transaction (commit after success).  The desktop upload
    endpoint calls this automatically after the import transaction finishes.
    """

    daily = rebuild_daily_metrics(session)
    baselines = rebuild_baselines(session)
    assessments = rebuild_assessments(session)
    scoring = rebuild_scoring(session)
    return {
        "status": "completed",
        "daily_total_rows": daily.total_rows,
        "daily_per_metric": daily.per_metric,
        "baseline_total_rows": baselines.total_rows,
        "baseline_sufficient_rows": baselines.sufficient_rows,
        "baseline_insufficient_rows": baselines.insufficient_rows,
        "baseline_per_metric": baselines.per_metric,
        "assessment_total_rows": assessments.total_rows,
        "assessment_metric_rows": assessments.metric_rows,
        "assessment_dimension_rows": assessments.dimension_rows,
        "assessment_overall_rows": assessments.overall_rows,
        "assessment_per_window": assessments.per_window,
        "scoring": scoring,
    }
