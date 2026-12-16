from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    JSON,
    String,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.mixins import CreatedAtMixin


class SourceAsset(CreatedAtMixin, Base):
    """Index entry for an ECG/GPX/CDA/XML file; raw content is not stored."""

    __tablename__ = "source_assets"
    __table_args__ = (
        CheckConstraint("length(file_sha256) = 64", name="file_sha256_len"),
        Index("ix_source_assets_asset_type", "asset_type"),
        Index("ix_source_assets_import_batch_id", "import_batch_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    asset_type: Mapped[str] = mapped_column(String(30), nullable=False)
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    file_sha256: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    file_size_bytes: Mapped[int | None] = mapped_column(BigInteger)
    record_count: Mapped[int | None] = mapped_column()
    started_at_utc: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ended_at_utc: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    metadata_json: Mapped[dict | None] = mapped_column(JSON)

    import_batch_id: Mapped[int] = mapped_column(
        ForeignKey("import_batches.id", ondelete="RESTRICT"), nullable=False
    )
