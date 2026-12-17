from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.ai.validation import AIAnswer


class InsightGenerateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["weekly_summary", "metric_trend"] = "weekly_summary"
    metric: str | None = None
    window: Literal["7", "30", "90", "365"] | None = None


class AIChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: str = Field(min_length=1, max_length=1000)


class HealthInsightSummaryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    insight_type: str
    assessment_id: int | None
    metric: str | None
    period_start: date | None
    period_end: date | None
    text: str | None
    model_id: str | None
    prompt_version: str | None
    generated_at: datetime | None
    status: str
    error_message: str | None


class HealthInsightDetailOut(HealthInsightSummaryOut):
    structured_answer: AIAnswer | None = None
    evidence_json: dict[str, Any] = Field(default_factory=dict)


class HealthInsightListOut(BaseModel):
    items: list[HealthInsightSummaryOut]
    total: int
    limit: int
    offset: int


class AIChatOut(BaseModel):
    insight_id: int
    text: str
    structured_answer: AIAnswer
    model_id: str | None
    prompt_version: str
    request_id: str | None
    usage: dict[str, Any] | None


class AIStatusOut(BaseModel):
    enabled: bool
    configured: bool
    model_id: str | None
    prompt_versions: dict[str, str]
    fallback_message: str
    privacy_notice: str
