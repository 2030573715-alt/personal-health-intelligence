"""Phase 6 AI orchestration over the read-only health tool layer.

Only the `health_insights` audit table is written.  The model cannot change
daily metrics, baselines, assessments, raw samples or files.  The service can
be tested with any provider exposing ``complete(messages, tools=...)``.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import time
import uuid
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any, Protocol

from sqlalchemy.orm import Session

from app.ai.errors import (
    AIError,
    DISABLED_MESSAGE,
    NOT_CONFIGURED_MESSAGE,
    UPSTREAM_MESSAGE,
)
from app.ai.prompts import (
    METRIC_INSTRUCTION,
    METRIC_PROMPT_VERSION,
    QA_INSTRUCTION,
    QA_PROMPT_VERSION,
    WEEKLY_INSTRUCTION,
    WEEKLY_PROMPT_VERSION,
    system_prompt,
)
from app.ai.tools import TOOL_NAMES, HealthToolRegistry, ToolError
from app.analytics.scoring.v3_service import build_overview
from app.ai.validation import (
    AIAnswer,
    parse_answer,
    render_answer,
    requires_data_gaps,
    validate_answer,
)
from app.analytics.assessments import latest_metric_assessment, latest_snapshot
from app.analytics.metrics import METRICS
from app.core.config import Settings
from app.models.health_insight import HealthInsight
from app.models.mixins import utcnow

logger = logging.getLogger(__name__)

MAX_TOOL_ROUNDS = 4
MAX_TOOL_CALLS = 12

_EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_PHONE_RE = re.compile(r"(?<!\d)(?:\+?86[- ]?)?1[3-9]\d{9}(?!\d)")
_COORD_RE = re.compile(r"-?\d{1,3}\.\d{4,}\s*[,，]\s*-?\d{1,3}\.\d{4,}")
_ID_RE = re.compile(r"(?<!\d)\d{17}[\dXx](?!\d)")
_NAME_RE = re.compile(r"(我叫|姓名\s*[:：]?|名字\s*[:：]?)\s*([^\s，,。；;]{1,20})")


def scrub_question(text: str, *, secret_values: list[str] | None = None) -> str:
    """Remove a few obvious PII shapes from free-text questions before sending."""

    redacted = _EMAIL_RE.sub("[email已隐藏]", text)
    redacted = _PHONE_RE.sub("[电话已隐藏]", redacted)
    redacted = _COORD_RE.sub("[坐标已隐藏]", redacted)
    redacted = _ID_RE.sub("[证件号已隐藏]", redacted)
    redacted = _NAME_RE.sub(lambda match: match.group(1) + "[姓名已隐藏]", redacted)
    for secret in secret_values or []:
        if secret:
            redacted = redacted.replace(secret, "[密钥已隐藏]")
    return redacted


class AIProvider(Protocol):
    def complete(
        self,
        messages: list[dict[str, Any]],
        *,
        tools: list[dict[str, Any]] | None = None,
        max_tokens: int = 800,
        temperature: float = 0.2,
    ) -> Any: ...


@dataclass(slots=True)
class AuditContext:
    request_id: str
    insight_type: str
    prompt_version: str
    model_id: str
    started_utc: datetime
    started_perf: float
    metric: str | None = None
    period_start: date | None = None
    period_end: date | None = None
    assessment_id: int | None = None
    question_sha256: str | None = None
    question_redacted: str | None = None
    evidence: dict[str, Any] = field(default_factory=dict)
    tool_calls: list[dict[str, Any]] = field(default_factory=list)
    usage: dict[str, int] = field(
        default_factory=lambda: {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}
    )
    provider_request_ids: list[str] = field(default_factory=list)
    finish_reasons: list[str] = field(default_factory=list)


class AIService:
    def __init__(self, session: Session, settings: Settings, provider: AIProvider | None) -> None:
        self.session = session
        self.settings = settings
        self.provider = provider

    def _require_ready(self) -> None:
        if not self.settings.ai_enabled:
            raise AIError("ai_disabled", DISABLED_MESSAGE, status_code=503)
        if self.provider is None or not self.settings.ai_configured:
            raise AIError("ai_not_configured", NOT_CONFIGURED_MESSAGE, status_code=503)

    def _new_context(
        self,
        insight_type: str,
        prompt_version: str,
        *,
        metric: str | None = None,
        period_start: date | None = None,
        period_end: date | None = None,
        assessment_id: int | None = None,
        question: str | None = None,
    ) -> AuditContext:
        ctx = AuditContext(
            request_id=str(uuid.uuid4()),
            insight_type=insight_type,
            prompt_version=prompt_version,
            model_id=self.settings.zhipu_model.strip(),
            started_utc=utcnow(),
            started_perf=time.perf_counter(),
            metric=metric,
            period_start=period_start,
            period_end=period_end,
            assessment_id=assessment_id,
        )
        if question is not None:
            ctx.question_sha256 = hashlib.sha256(question.encode("utf-8")).hexdigest()
            ctx.question_redacted = scrub_question(
                question,
                secret_values=[self.settings.zhipu_api_key_value or ""],
            )
        return ctx

    def _add_evidence(
        self,
        ctx: AuditContext,
        evidence_id: str,
        name: str,
        arguments: Any,
        result: dict,
        *,
        origin: str,
        round_number: int = 0,
    ) -> None:
        ctx.evidence[evidence_id] = result
        ctx.tool_calls.append(
            {
                "round": round_number,
                "origin": origin,
                "name": name,
                "arguments": arguments,
                "evidence_id": evidence_id,
                "ok": True,
            }
        )

    def _merge_result(self, ctx: AuditContext, result: Any) -> None:
        usage = getattr(result, "usage", None)
        if isinstance(usage, dict):
            for key in ("prompt_tokens", "completion_tokens", "total_tokens"):
                value = usage.get(key)
                if isinstance(value, int):
                    ctx.usage[key] += value
        provider_id = getattr(result, "provider_request_id", None)
        if isinstance(provider_id, str) and provider_id and provider_id not in ctx.provider_request_ids:
            ctx.provider_request_ids.append(provider_id)
        finish_reason = getattr(result, "finish_reason", None)
        if isinstance(finish_reason, str) and finish_reason:
            ctx.finish_reasons.append(finish_reason)

    def _evidence_block(self, ctx: AuditContext, evidence_ids: list[str]) -> str:
        lines = []
        for evidence_id in evidence_ids:
            tool = next(
                (item["name"] for item in ctx.tool_calls if item.get("evidence_id") == evidence_id),
                "",
            )
            lines.append(
                json.dumps(
                    {
                        "evidence_id": evidence_id,
                        "tool": tool,
                        "result": ctx.evidence[evidence_id],
                    },
                    ensure_ascii=False,
                    separators=(",", ":"),
                )
            )
        return "\n".join(lines)

    def _initial_messages(
        self, ctx: AuditContext, instruction: str, evidence_ids: list[str]
    ) -> list[dict[str, Any]]:
        user = instruction
        if evidence_ids:
            user += "\n\n以下是后端只读工具已获取的结构化证据（只可引用这些 E 编号）：\n"
            user += self._evidence_block(ctx, evidence_ids)
        return [
            {"role": "system", "content": system_prompt(ctx.period_end)},
            {"role": "user", "content": user},
        ]

    def _converse(
        self,
        ctx: AuditContext,
        messages: list[dict[str, Any]],
        registry: HealthToolRegistry,
        *,
        require_observations: bool,
    ) -> AIAnswer:
        next_number = max(
            (int(key[1:]) for key in ctx.evidence if key.startswith("E") and key[1:].isdigit()),
            default=0,
        ) + 1
        model_tool_calls = 0
        tools = registry.tool_specs()
        for round_number in range(1, MAX_TOOL_ROUNDS + 1):
            result = self.provider.complete(
                messages,
                tools=tools,
                max_tokens=self.settings.ai_max_output_tokens,
            )
            self._merge_result(ctx, result)
            calls = result.tool_calls if isinstance(result.tool_calls, list) else []
            if calls:
                messages.append(
                    {
                        "role": "assistant",
                        "content": result.content or "",
                        "tool_calls": calls,
                    }
                )
                for index, call in enumerate(calls):
                    model_tool_calls += 1
                    if model_tool_calls > MAX_TOOL_CALLS:
                        raise AIError(
                            "ai_tool_call_limit",
                            "AI 工具调用次数超过上限，未采用结果；非 AI 功能仍可使用。",
                            status_code=502,
                        )
                    call_id = call.get("id") if isinstance(call, dict) else None
                    call_id = call_id or f"call_{round_number}_{index}"
                    function = call.get("function") if isinstance(call, dict) else None
                    name = function.get("name") if isinstance(function, dict) else ""
                    arguments = function.get("arguments") if isinstance(function, dict) else "{}"
                    try:
                        tool_result = registry.call(name, arguments)
                    except ToolError as exc:
                        ctx.tool_calls.append(
                            {
                                "round": round_number,
                                "origin": "model",
                                "name": name,
                                "arguments": arguments,
                                "ok": False,
                                "error_code": exc.code,
                            }
                        )
                        messages.append(
                            {
                                "role": "tool",
                                "tool_call_id": call_id,
                                "content": json.dumps(
                                    {"error": {"code": exc.code, "message": exc.message}},
                                    ensure_ascii=False,
                                ),
                            }
                        )
                        continue
                    evidence_id = f"E{next_number}"
                    next_number += 1
                    self._add_evidence(
                        ctx, evidence_id, name, arguments, tool_result,
                        origin="model", round_number=round_number,
                    )
                    messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": call_id,
                            "content": json.dumps(
                                {"evidence_id": evidence_id, "tool": name, "result": tool_result},
                                ensure_ascii=False,
                                separators=(",", ":"),
                            ),
                        }
                    )
                continue
            content = result.content or ""
            answer = parse_answer(content)
            validate_answer(
                answer,
                ctx.evidence,
                require_gaps=requires_data_gaps(ctx.evidence),
                require_observations=require_observations or bool(ctx.evidence),
                secret_values=[self.settings.zhipu_api_key_value or ""],
            )
            return answer
        raise AIError(
            "ai_tool_loop_exceeded",
            "AI 工具调用轮次超过上限，未采用结果；非 AI 功能仍可使用。",
            status_code=502,
        )

    def _success(self, ctx: AuditContext, answer: AIAnswer) -> HealthInsight:
        latency_ms = round((time.perf_counter() - ctx.started_perf) * 1000, 1)
        evidence_json = {
            "request_id": ctx.request_id,
            "request_status": "success",
            "purpose": ctx.insight_type,
            "model_id": ctx.model_id,
            "prompt_version": ctx.prompt_version,
            "tool_calls": ctx.tool_calls,
            "allowed_tool_names": list(TOOL_NAMES),
            "evidence": ctx.evidence,
            "usage": ctx.usage,
            "provider_request_ids": ctx.provider_request_ids,
            "finish_reasons": ctx.finish_reasons,
            "latency_ms": latency_ms,
            "structured_answer": answer.model_dump(),
            "validation": {
                "output_schema": "passed",
                "numeric_grounding": "passed",
                "safety": "passed",
                "data_gaps_required": requires_data_gaps(ctx.evidence),
                "data_gaps_present": bool(answer.data_gaps),
            },
            "question_sha256": ctx.question_sha256,
            "question_redacted": ctx.question_redacted,
        }
        row = HealthInsight(
            insight_type=ctx.insight_type,
            assessment_id=ctx.assessment_id,
            metric=ctx.metric,
            period_start=ctx.period_start,
            period_end=ctx.period_end,
            evidence_json=evidence_json,
            text=render_answer(answer),
            model_id=ctx.model_id,
            prompt_version=ctx.prompt_version,
            generated_at=utcnow(),
            status="success",
            error_message=None,
        )
        self.session.add(row)
        self.session.commit()
        self.session.refresh(row)
        return row

    def _failure(self, ctx: AuditContext, error: AIError) -> None:
        evidence_json = {
            "request_id": ctx.request_id,
            "request_status": "failed",
            "purpose": ctx.insight_type,
            "model_id": ctx.model_id,
            "prompt_version": ctx.prompt_version,
            "tool_calls": ctx.tool_calls,
            "allowed_tool_names": list(TOOL_NAMES),
            "evidence": ctx.evidence,
            "usage": ctx.usage,
            "provider_request_ids": ctx.provider_request_ids,
            "finish_reasons": ctx.finish_reasons,
            "latency_ms": round((time.perf_counter() - ctx.started_perf) * 1000, 1),
            "error_code": error.code,
            "provider_code": error.provider_code,
            "retry_after_seconds": error.retry_after_seconds,
            "question_sha256": ctx.question_sha256,
            "question_redacted": ctx.question_redacted,
        }
        try:
            row = HealthInsight(
                insight_type=ctx.insight_type,
                assessment_id=ctx.assessment_id,
                metric=ctx.metric,
                period_start=ctx.period_start,
                period_end=ctx.period_end,
                evidence_json=evidence_json,
                text=None,
                model_id=ctx.model_id,
                prompt_version=ctx.prompt_version,
                generated_at=utcnow(),
                status="failed",
                error_message=error.message,
            )
            self.session.add(row)
            self.session.commit()
            self.session.refresh(row)
            error.audit_insight_id = row.id  # type: ignore[attr-defined]
        except Exception:
            logger.error("Could not persist AI failure audit row (request_id=%s)", ctx.request_id)
            self.session.rollback()

    def _latest_data_date(self) -> date | None:
        for window in ("7", "30", "90", "365"):
            overall, _dims, _metrics = latest_snapshot(self.session, window)
            if overall is not None:
                return overall.period_end
        return None

    def _run(self, ctx: AuditContext, messages: list[dict[str, Any]], registry: HealthToolRegistry, *, require_observations: bool) -> HealthInsight:
        try:
            answer = self._converse(ctx, messages, registry, require_observations=require_observations)
            return self._success(ctx, answer)
        except AIError as exc:
            self._failure(ctx, exc)
            raise
        except Exception as exc:  # noqa: BLE001 - avoid leaking provider/user data in a 500
            logger.error("AI flow failed unexpectedly (request_id=%s type=%s)", ctx.request_id, type(exc).__name__)
            error = AIError("ai_internal_error", UPSTREAM_MESSAGE, status_code=503)
            self._failure(ctx, error)
            raise error from exc

    def generate_weekly_summary(self, window: str = "7") -> HealthInsight:
        self._require_ready()
        if window != "7":
            raise AIError("ai_bad_request", "周报固定使用 7 天窗口。", status_code=422)
        overall, _dimensions, _metrics = latest_snapshot(self.session, window)
        if overall is None:
            raise AIError("ai_data_unavailable", "尚无趋势评估，请先运行 Phase 5 评估重建。", status_code=409)
        if build_overview(self.session) is None:
            raise AIError("ai_data_unavailable", "尚无 V3.0 四维评分快照，请先运行 analytics rebuild。", status_code=409)
        ctx = self._new_context(
            "weekly_summary",
            WEEKLY_PROMPT_VERSION,
            period_start=overall.period_start,
            period_end=overall.period_end,
            assessment_id=overall.id,
        )
        registry = HealthToolRegistry(self.session)
        v3_result = registry.call("get_v3_scoring", {"dimension": "overall"})
        if not v3_result.get("found"):
            raise AIError("ai_data_unavailable", "尚无 V3.0 四维评分快照，请先运行 analytics rebuild。", status_code=409)
        self._add_evidence(
            ctx, "E1", "get_v3_scoring", {"dimension": "overall"},
            v3_result, origin="backend_prefetch",
        )
        result = registry.call("get_health_assessment", {"dimension": "overall", "window": window})
        if not result.get("found"):
            raise AIError("ai_data_unavailable", "尚无可用的个人健康摘要。", status_code=409)
        self._add_evidence(
            ctx, "E2", "get_health_assessment", {"dimension": "overall", "window": window},
            result, origin="backend_prefetch",
        )
        messages = self._initial_messages(
            ctx,
            WEEKLY_INSTRUCTION.format(end=overall.period_end.isoformat()),
            ["E1", "E2"],
        )
        return self._run(ctx, messages, registry, require_observations=True)

    def explain_metric(self, metric: str, window: str = "30") -> HealthInsight:
        self._require_ready()
        if metric not in METRICS:
            raise AIError("unknown_metric", "未知指标。", status_code=404)
        row = latest_metric_assessment(self.session, metric, window)
        if row is None:
            raise AIError("ai_data_unavailable", "尚无该指标的趋势评估，请先运行 Phase 5 评估重建。", status_code=409)
        ctx = self._new_context(
            "metric_trend",
            METRIC_PROMPT_VERSION,
            metric=metric,
            period_start=row.period_start,
            period_end=row.period_end,
            assessment_id=row.id,
        )
        registry = HealthToolRegistry(self.session)
        first = registry.call("get_metric_summary", {"metric": metric, "window": window})
        second = registry.call("get_data_coverage", {"metric": metric, "window": window})
        self._add_evidence(
            ctx, "E1", "get_metric_summary", {"metric": metric, "window": window},
            first, origin="backend_prefetch",
        )
        self._add_evidence(
            ctx, "E2", "get_data_coverage", {"metric": metric, "window": window},
            second, origin="backend_prefetch",
        )
        messages = self._initial_messages(
            ctx,
            METRIC_INSTRUCTION.format(metric=metric, label=METRICS[metric].label, window=window),
            ["E1", "E2"],
        )
        return self._run(ctx, messages, registry, require_observations=True)

    def answer_question(self, question: str) -> HealthInsight:
        self._require_ready()
        original = question.strip()
        if not original or len(original) > 1000:
            raise AIError("invalid_question", "请输入 1–1000 字的健康数据问题。", status_code=422)
        ctx = self._new_context(
            "health_qa",
            QA_PROMPT_VERSION,
            question=original,
        )
        latest = self._latest_data_date()
        messages = [
            {"role": "system", "content": system_prompt(latest)},
            {"role": "user", "content": QA_INSTRUCTION.format(question=ctx.question_redacted or "")},
        ]
        registry = HealthToolRegistry(self.session)
        return self._run(ctx, messages, registry, require_observations=False)
