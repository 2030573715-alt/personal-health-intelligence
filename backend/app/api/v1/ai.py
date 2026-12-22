from __future__ import annotations

import time

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.ai.client import ZhipuClient
from app.ai.dependencies import get_ai_provider, get_ai_settings, reset_ai_provider
from app.ai.errors import AIError
from app.ai.prompts import PROMPT_VERSIONS
from app.ai.runtime_settings import apply_overrides, key_hint, key_source, read_store, write_store
from app.ai.service import AIService
from app.analytics.metrics import METRICS
from app.core.config import Settings
from app.core.errors import AppError
from app.db.session import get_db
from app.schemas.ai import (
    AIChatOut,
    AIChatRequest,
    AISettingsOut,
    AISettingsTestOut,
    AISettingsTestRequest,
    AISettingsUpdate,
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


#: what the connectivity test sends. It carries no health data at all: the
#: point of it is to find out whether the address, the model and the key work.
PING = "这是一次连通性测试。请只回复四个字：连通正常。"

#: the answer is shown on the page, so it is cut rather than pasted whole
REPLY_LIMIT = 200


def _settings_out(settings) -> AISettingsOut:
    key = settings.zhipu_api_key_value
    return AISettingsOut(
        enabled=settings.ai_enabled,
        base_url=settings.zhipu_base_url,
        model=settings.zhipu_model,
        has_key=bool(key),
        key_hint=key_hint(key),
        key_source=key_source(settings),
        configured=settings.ai_configured,
    )


@router.get("/settings", response_model=AISettingsOut)
def read_ai_settings(settings=Depends(get_ai_settings)) -> AISettingsOut:
    """The configuration in force. The key itself is never returned."""
    return _settings_out(settings)


@router.put("/settings", response_model=AISettingsOut)
def write_ai_settings(
    payload: AISettingsUpdate,
    settings=Depends(get_ai_settings),
) -> AISettingsOut:
    """Keep what the page asked for, and use it from the next request on.

    A key is only replaced when the page sends one: leaving it out keeps the
    key already stored, so the address and the model can be changed without
    typing the key again. An empty string clears it.
    """
    stored = read_store()
    data: dict = {
        "enabled": payload.enabled,
        "base_url": payload.base_url.strip(),
        "model": payload.model.strip(),
    }
    if payload.api_key is not None:
        data["api_key"] = payload.api_key.strip()
    elif isinstance(stored.get("api_key"), str):
        data["api_key"] = stored["api_key"]
    write_store(data)
    # the client holds the address, the model and the key it was built with
    reset_ai_provider()
    return _settings_out(apply_overrides(settings))


@router.post("/settings/test", response_model=AISettingsTestOut)
def test_ai_settings(
    payload: AISettingsTestRequest,
    settings=Depends(get_ai_settings),
) -> AISettingsTestOut:
    """Call the model for real with what is in the form, and bring back what
    it answered.

    Anything the form leaves out falls back to what is stored, so the test
    can be run with the key already saved and not retyped. Nothing about the
    reader's health is sent: the whole message is `PING`.
    """
    # a field the form left out falls back to what is stored; a field the
    # form sent empty is empty, and is reported as missing rather than
    # quietly testing something the reader did not ask for
    base_url = (settings.zhipu_base_url if payload.base_url is None else payload.base_url).strip()
    model = (settings.zhipu_model if payload.model is None else payload.model).strip()
    key = settings.zhipu_api_key_value if payload.api_key is None else payload.api_key.strip()
    if not key or not model or not base_url:
        missing = [name for name, value in (("接口地址", base_url), ("模型", model), ("API Key", key)) if not value]
        return AISettingsTestOut(
            ok=False,
            model=model or None,
            error_code="ai_not_configured",
            error_message=f"还缺少：{'、'.join(missing)}。",
        )
    client = ZhipuClient(
        api_key=key,
        base_url=base_url,
        model=model,
        # a test is one short call: it neither waits a minute nor retries
        timeout=min(30.0, settings.ai_request_timeout),
        max_retries=0,
        thinking=settings.ai_thinking,
    )
    started = time.perf_counter()
    try:
        result = client.complete(
            [{"role": "user", "content": PING}],
            max_tokens=min(64, settings.ai_max_output_tokens),
            temperature=0.0,
        )
    except AIError as exc:
        return AISettingsTestOut(
            ok=False,
            model=model,
            latency_ms=int((time.perf_counter() - started) * 1000),
            error_code=exc.code,
            error_message=exc.message,
        )
    except Exception as exc:  # a client that cannot even be built
        return AISettingsTestOut(
            ok=False,
            model=model,
            latency_ms=int((time.perf_counter() - started) * 1000),
            error_code="ai_client_error",
            error_message=f"无法连接：{type(exc).__name__}",
        )
    finally:
        client.close()
    reply = (result.content or "").strip()
    return AISettingsTestOut(
        ok=True,
        reply=reply[:REPLY_LIMIT] or None,
        model=model,
        latency_ms=int((time.perf_counter() - started) * 1000),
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
