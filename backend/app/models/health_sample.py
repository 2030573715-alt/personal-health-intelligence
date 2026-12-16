from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.mixins import CreatedAtMixin


class HealthSample(CreatedAtMixin, Base):
    __tablename__ = "health_samples"
    __table_args__ = (
        CheckConstraint(
            "value_numeric IS NOT NULL OR value_text IS NOT NULL",
            name="value_present",
        ),
        CheckConstraint("end_time_utc >= start_time_utc", name="time_order"),
        CheckConstraint("length(source_hash) = 64", name="source_hash_len"),
        Index("ix_health_samples_type_start", "sample_type", "start_time_utc"),
        Index("ix_health_samples_local_date_type", "local_date", "sample_type"),
        Index("ix_health_samples_import_batch_id", "import_batch_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    sample_type: Mapped[str] = mapped_column(String(120), nullable=False)

    value_numeric: Mapped[float | None] = mapped_column(Float)
    value_text: Mapped[str | None] = mapped_column(Text)
    unit: Mapped[str | None] = mapped_column(String(50))
    original_unit: Mapped[str | None] = mapped_column(String(50))

    start_time_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    end_time_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    original_tz_offset_minutes: Mapped[int | None] = mapped_column()
    local_date: Mapped[date] = mapped_column(Date, nullable=False)

    source_name: Mapped[str] = mapped_column(String(255), nullable=False)
    source_version: Mapped[str | None] = mapped_column(String(100))
    device_name: Mapped[str | None] = mapped_column(String(255))
    device_hardware: Mapped[str | None] = mapped_column(String(255))
    device_software: Mapped[str | None] = mapped_column(String(100))

    source_record_id: Mapped[str | None] = mapped_column(String(255))
    source_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    metadata_json: Mapped[dict | None] = mapped_column(JSON)

    import_batch_id: Mapped[int] = mapped_column(
        ForeignKey("import_batches.id", ondelete="RESTRICT"), nullable=False
    )
