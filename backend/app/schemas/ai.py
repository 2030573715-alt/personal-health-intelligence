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


class AISettingsOut(BaseModel):
    """What the page is told about the AI configuration. Never the key."""

    enabled: bool
    base_url: str
    model: str
    has_key: bool
    key_hint: str | None
    #: where the key in force comes from: the page, `.env`, or nowhere
    key_source: Literal["page", "env", "none"]
    configured: bool


class AISettingsUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: bool
    base_url: str = Field(min_length=1, max_length=500)
    model: str = Field(min_length=1, max_length=200)
    #: omitted or null keeps the key already stored; an empty string clears it
    api_key: str | None = Field(default=None, max_length=500)


class AISettingsTestRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    #: what is in the form; anything left out falls back to what is stored
    base_url: str | None = Field(default=None, max_length=500)
    model: str | None = Field(default=None, max_length=200)
    api_key: str | None = Field(default=None, max_length=500)


class AISettingsTestOut(BaseModel):
    ok: bool
    #: what the model actually answered, when it did
    reply: str | None = None
    model: str | None = None
    latency_ms: int = 0
    error_code: str | None = None
    error_message: str | None = None
