from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    Float,
    Index,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.mixins import CreatedAtMixin, utcnow


class DailyMetric(CreatedAtMixin, Base):
    __tablename__ = "daily_metrics"
    __table_args__ = (
        UniqueConstraint("local_date", "metric", name="uq_daily_metrics_date_metric"),
        CheckConstraint("sample_count >= 0", name="sample_count_non_negative"),
        Index("ix_daily_metrics_metric_local_date", "metric", "local_date"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    local_date: Mapped[date] = mapped_column(Date, nullable=False)
    metric: Mapped[str] = mapped_column(String(120), nullable=False)

    value_mean: Mapped[float | None] = mapped_column(Float)
    value_median: Mapped[float | None] = mapped_column(Float)
    value_min: Mapped[float | None] = mapped_column(Float)
    value_max: Mapped[float | None] = mapped_column(Float)
    value_sum: Mapped[float | None] = mapped_column(Float)

    sample_count: Mapped[int] = mapped_column(default=0, nullable=False)
    unit: Mapped[str | None] = mapped_column(String(50))
    algorithm_version: Mapped[str] = mapped_column(String(50), default="v1", nullable=False)
    computed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
