from __future__ import annotations

from datetime import date

from sqlalchemy import (
    CheckConstraint,
    Date,
    Float,
    Index,
    JSON,
    String,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.mixins import CreatedAtMixin

TREND_LABELS = (
    "improving",
    "stable",
    "declining",
    "fluctuating",
    "out_of_baseline",
    "insufficient_data",
)
TREND_LABEL_SQL = "trend_label IN (" + ", ".join(f"'{value}'" for value in TREND_LABELS) + ")"


class HealthAssessment(CreatedAtMixin, Base):
    __tablename__ = "health_assessments"
    __table_args__ = (
        CheckConstraint(TREND_LABEL_SQL, name="trend_label_valid"),
        CheckConstraint("period_end >= period_start", name="period_order"),
        Index("ix_health_assessments_dimension_period_end", "dimension", "period_end"),
        Index("ix_health_assessments_metric_period_end", "metric", "period_end"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    dimension: Mapped[str] = mapped_column(String(60), nullable=False)
    metric: Mapped[str | None] = mapped_column(String(120))

    period_start: Mapped[date] = mapped_column(Date, nullable=False)
    period_end: Mapped[date] = mapped_column(Date, nullable=False)

    current_period_value: Mapped[float | None] = mapped_column(Float)
    reference_period_value: Mapped[float | None] = mapped_column(Float)
    trend_label: Mapped[str] = mapped_column(String(30), nullable=False)
    deviation: Mapped[float | None] = mapped_column(Float)
    data_sufficiency: Mapped[str] = mapped_column(String(30), nullable=False)
    rule_version: Mapped[str] = mapped_column(String(50), nullable=False)
    evidence_json: Mapped[dict] = mapped_column(JSON, nullable=False)
