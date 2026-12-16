from __future__ import annotations

from datetime import date
from typing import Any

from sqlalchemy import select
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from app.models.daily_metric import DailyMetric
from app.models.health_assessment import HealthAssessment
from app.models.health_baseline import HealthBaseline
from app.models.health_insight import HealthInsight
from app.models.mixins import utcnow
from app.repositories.base import BaseRepository


class DailyMetricRepository(BaseRepository[DailyMetric]):
    model = DailyMetric

    def get_by_date(self, metric: str, local_date: date) -> DailyMetric | None:
        statement = select(DailyMetric).where(
            DailyMetric.metric == metric, DailyMetric.local_date == local_date
        )
        return self.session.scalar(statement)

    def list_series(
        self, metric: str, *, start_date: date | None = None, end_date: date | None = None
    ) -> list[DailyMetric]:
        statement = select(DailyMetric).where(DailyMetric.metric == metric)
        if start_date is not None:
            statement = statement.where(DailyMetric.local_date >= start_date)
        if end_date is not None:
            statement = statement.where(DailyMetric.local_date <= end_date)
        statement = statement.order_by(DailyMetric.local_date)
        return list(self.session.scalars(statement))

    def upsert(
        self,
        *,
        local_date: date,
        metric: str,
        values: dict[str, Any],
        algorithm_version: str = "v1",
    ) -> None:
        row = {
            "local_date": local_date,
            "metric": metric,
            "value_mean": values.get("value_mean"),
            "value_median": values.get("value_median"),
            "value_min": values.get("value_min"),
            "value_max": values.get("value_max"),
            "value_sum": values.get("value_sum"),
            "sample_count": values.get("sample_count", 0),
            "unit": values.get("unit"),
            "algorithm_version": algorithm_version,
            "computed_at": utcnow(),
        }
        statement = sqlite_insert(DailyMetric.__table__).values(**row)
        statement = statement.on_conflict_do_update(
            index_elements=["local_date", "metric"],
            set_={
                "value_mean": row["value_mean"],
                "value_median": row["value_median"],
                "value_min": row["value_min"],
                "value_max": row["value_max"],
                "value_sum": row["value_sum"],
                "sample_count": row["sample_count"],
                "unit": row["unit"],
                "algorithm_version": row["algorithm_version"],
                "computed_at": row["computed_at"],
            },
        )
        self.session.execute(statement)
        self.session.flush()


class HealthBaselineRepository(BaseRepository[HealthBaseline]):
    model = HealthBaseline

    def get_latest(self, metric: str) -> HealthBaseline | None:
        statement = (
            select(HealthBaseline)
            .where(HealthBaseline.metric == metric)
            .order_by(HealthBaseline.window_end.desc(), HealthBaseline.id.desc())
            .limit(1)
        )
        return self.session.scalar(statement)


class HealthAssessmentRepository(BaseRepository[HealthAssessment]):
    model = HealthAssessment

    def list_by_dimension(self, dimension: str, *, limit: int = 100) -> list[HealthAssessment]:
        statement = (
            select(HealthAssessment)
            .where(HealthAssessment.dimension == dimension)
            .order_by(HealthAssessment.period_end.desc(), HealthAssessment.id.desc())
            .limit(limit)
        )
        return list(self.session.scalars(statement))


class HealthInsightRepository(BaseRepository[HealthInsight]):
    model = HealthInsight

    def list_recent(self, *, limit: int = 50) -> list[HealthInsight]:
        statement = select(HealthInsight).order_by(HealthInsight.id.desc()).limit(limit)
        return list(self.session.scalars(statement))
