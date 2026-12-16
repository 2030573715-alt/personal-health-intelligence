from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    Float,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.mixins import CreatedAtMixin, utcnow


class HealthBaseline(CreatedAtMixin, Base):
    __tablename__ = "health_baselines"
    __table_args__ = (
        UniqueConstraint(
            "metric",
            "window_start",
            "window_end",
            "algorithm_version",
            name="uq_health_baselines_metric_window_version",
        ),
        CheckConstraint("window_end >= window_start", name="window_order"),
        CheckConstraint("window_days > 0", name="window_days_positive"),
        CheckConstraint("sample_count >= 0", name="sample_count_non_negative"),
        CheckConstraint("valid_day_count >= 0", name="valid_day_count_non_negative"),
        Index("ix_health_baselines_metric_window_end", "metric", "window_end"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    metric: Mapped[str] = mapped_column(String(120), nullable=False)
    window_start: Mapped[date] = mapped_column(Date, nullable=False)
    window_end: Mapped[date] = mapped_column(Date, nullable=False)
    window_days: Mapped[int] = mapped_column(Integer, nullable=False)

    center_value: Mapped[float | None] = mapped_column(Float)
    dispersion_low: Mapped[float | None] = mapped_column(Float)
    dispersion_high: Mapped[float | None] = mapped_column(Float)
    unit: Mapped[str | None] = mapped_column(String(50))

    sample_count: Mapped[int] = mapped_column(default=0, nullable=False)
    valid_day_count: Mapped[int] = mapped_column(default=0, nullable=False)
    algorithm_version: Mapped[str] = mapped_column(String(50), default="v1", nullable=False)
    computed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
