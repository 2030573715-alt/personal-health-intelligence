"""Phase 4 daily metrics/baselines and Phase 5 trend assessments.

Phase 6 AI insight generation is intentionally not part of this package.
"""

from app.analytics.assessments import (
    assess_metric,
    latest_snapshot,
    rebuild_assessments,
)
from app.analytics.baselines import compute_baseline, rebuild_baselines
from app.analytics.daily_metrics import rebuild_daily_metrics
from app.analytics.queries import get_series

__all__ = [
    "assess_metric",
    "compute_baseline",
    "get_series",
    "latest_snapshot",
    "rebuild_assessments",
    "rebuild_baselines",
    "rebuild_daily_metrics",
]
