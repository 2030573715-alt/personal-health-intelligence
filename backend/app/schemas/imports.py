from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict


class ImportBatchOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    source_kind: str | None
    file_name: str | None
    file_sha256: str | None
    file_size_bytes: int | None
    started_at: datetime
    finished_at: datetime | None
    status: str
    records_seen: int
    records_inserted: int
    records_skipped_duplicate: int
    records_skipped_nested: int
    records_unsupported: int
    records_failed: int
    workouts_inserted: int
    activity_summaries_inserted: int
    error_summary: str | None
    summary_json: dict[str, Any] | None


class ImportBatchList(BaseModel):
    items: list[ImportBatchOut]
    total: int
    limit: int
    offset: int
