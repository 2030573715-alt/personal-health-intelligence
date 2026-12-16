from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.mixins import CreatedAtMixin


class HealthInsight(CreatedAtMixin, Base):
    __tablename__ = "health_insights"
    __table_args__ = (
        CheckConstraint(
            "status IN ('draft', 'success', 'failed', 'stale')",
            name="status_valid",
        ),
        Index("ix_health_insights_status_generated_at", "status", "generated_at"),
        Index("ix_health_insights_metric_period_end", "metric", "period_end"),
        Index("ix_health_insights_assessment_id", "assessment_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    insight_type: Mapped[str] = mapped_column(String(60), nullable=False)
    assessment_id: Mapped[int | None] = mapped_column(
        ForeignKey("health_assessments.id", ondelete="SET NULL")
    )

    metric: Mapped[str | None] = mapped_column(String(120))
    period_start: Mapped[date | None] = mapped_column(Date)
    period_end: Mapped[date | None] = mapped_column(Date)

    evidence_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    text: Mapped[str | None] = mapped_column(Text)
    model_id: Mapped[str | None] = mapped_column(String(120))
    prompt_version: Mapped[str | None] = mapped_column(String(50))
    generated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(20), default="draft", nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text)
