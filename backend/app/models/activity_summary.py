from __future__ import annotations

from datetime import date

from sqlalchemy import CheckConstraint, Date, Float, ForeignKey, Index, JSON, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.mixins import CreatedAtMixin


class ActivitySummary(CreatedAtMixin, Base):
    __tablename__ = "activity_summaries"
    __table_args__ = (
        CheckConstraint("length(source_hash) = 64", name="source_hash_len"),
        Index("ix_activity_summaries_local_date", "local_date"),
        Index("ix_activity_summaries_import_batch_id", "import_batch_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    local_date: Mapped[date] = mapped_column(Date, nullable=False)

    active_energy_kcal: Mapped[float | None] = mapped_column(Float)
    active_energy_goal_kcal: Mapped[float | None] = mapped_column(Float)
    exercise_time_min: Mapped[float | None] = mapped_column(Float)
    exercise_goal_min: Mapped[float | None] = mapped_column(Float)
    stand_hours: Mapped[float | None] = mapped_column(Float)
    stand_goal_hours: Mapped[float | None] = mapped_column(Float)
    move_time_min: Mapped[float | None] = mapped_column(Float)
    move_goal_min: Mapped[float | None] = mapped_column(Float)

    source_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    metadata_json: Mapped[dict | None] = mapped_column(JSON)

    import_batch_id: Mapped[int] = mapped_column(
        ForeignKey("import_batches.id", ondelete="RESTRICT"), nullable=False
    )
