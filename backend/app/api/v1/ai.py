from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.ai.dependencies import get_ai_provider, get_ai_settings
from app.ai.errors import AIError
from app.ai.prompts import PROMPT_VERSIONS
from app.ai.service import AIService
from app.analytics.metrics import METRICS
from app.core.config import Settings
from app.core.errors import AppError
from app.db.session import get_db
from app.schemas.ai import (
    AIChatOut,
    AIChatRequest,
    AIStatusOut,
    HealthInsightDetailOut,
    InsightGenerateRequest,
)

router = APIRouter(prefix="/ai", tags=["ai"])
FALLBACK = "AI 服务暂不可用；每日指标、个人基线与趋势评估仍可正常查看。"


def _detail(row) -> HealthInsightDetailOut:
    evidence = row.evidence_json or {}
    return HealthInsightDetailOut(
        id=row.id,
        insight_type=row.insight_type,
        assessment_id=row.assessment_id,
        metric=row.metric,
        period_start=row.period_start,
        period_end=row.period_end,
        text=row.text,
        model_id=row.model_id,
        prompt_version=row.prompt_version,
        generated_at=row.generated_at,
        status=row.status,
        error_message=row.error_message,
        structured_answer=evidence.get("structured_answer"),
        evidence_json=evidence,
    )


def _ai_error(exc: AIError) -> AppError:
    details = {
        "fallback": FALLBACK,
        "audit_insight_id": getattr(exc, "audit_insight_id", None),
        "retry_after_seconds": exc.retry_after_seconds,
    }
    return AppError(exc.code, exc.message, exc.status_code, details)


def _service(
    session: Session,
    settings: Settings,
    provider,
) -> AIService:
    return AIService(session, settings, provider)


@router.post("/insights/generate", response_model=HealthInsightDetailOut, status_code=201)
def generate_insight(
    payload: InsightGenerateRequest,
    session: Session = Depends(get_db),
    settings: Settings = Depends(get_ai_settings),
    provider=Depends(get_ai_provider),
) -> HealthInsightDetailOut:
    service = _service(session, settings, provider)
    try:
        if payload.kind == "weekly_summary":
            window = payload.window or "7"
            if window != "7":
                raise AppError("invalid_ai_request", "周报固定使用 7 天窗口。", status_code=422)
            row = service.generate_weekly_summary(window)
        else:
            if not payload.metric:
                raise AppError("invalid_ai_request", "metric_trend 需要 metric。", status_code=422)
            if payload.metric not in METRICS:
                raise AppError("unknown_metric", f"未知指标: {payload.metric}", status_code=404)
            row = service.explain_metric(payload.metric, payload.window or "30")
    except AIError as exc:
        raise _ai_error(exc) from exc
    return _detail(row)


@router.post("/chat", response_model=AIChatOut)
def chat(
    payload: AIChatRequest,
    session: Session = Depends(get_db),
    settings: Settings = Depends(get_ai_settings),
    provider=Depends(get_ai_provider),
) -> AIChatOut:
    service = _service(session, settings, provider)
    try:
        row = service.answer_question(payload.question)
    except AIError as exc:
        raise _ai_error(exc) from exc
    evidence = row.evidence_json or {}
    answer = evidence.get("structured_answer")
    if answer is None or row.text is None:  # pragma: no cover - defensive
        raise AppError("ai_invalid_output", "AI 返回内容缺少结构化结果，未予采用。", status_code=502)
    return AIChatOut(
        insight_id=row.id,
        text=row.text,
        structured_answer=answer,
        model_id=row.model_id,
        prompt_version=row.prompt_version or "",
        request_id=evidence.get("request_id"),
        usage=evidence.get("usage"),
    )


@router.get("/status", response_model=AIStatusOut)
def ai_status(settings: Settings = Depends(get_ai_settings)) -> AIStatusOut:
    configured = settings.ai_configured
    return AIStatusOut(
        enabled=settings.ai_enabled,
        configured=configured,
        model_id=settings.zhipu_model.strip() or None,
        prompt_versions=PROMPT_VERSIONS,
        fallback_message=FALLBACK if not configured else "AI 可用；请求仅在用户主动触发时发送。",
        privacy_notice="仅发送完成请求所需的后端结构化健康摘要；不发送原始 XML、ECG、GPS 或设备唯一标识。",
    )
