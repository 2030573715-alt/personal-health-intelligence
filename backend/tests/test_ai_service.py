from __future__ import annotations

import json
from datetime import date, timedelta

import pytest
from sqlalchemy import func, select

from app.ai.client import ChatResult
from app.ai.errors import AIError
from app.ai.service import AIService, scrub_question
from app.analytics.assessments import rebuild_assessments
from app.analytics.scoring.engine import rebuild_scoring
from app.core.config import Settings
from app.models.health_insight import HealthInsight
from tests.analytics_fixtures import add_daily_value

END = date(2026, 12, 31)


class SequenceProvider:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls: list[dict] = []

    def complete(self, messages, *, tools=None, max_tokens=800, temperature=0.2):
        self.calls.append({"messages": messages, "tools": tools, "max_tokens": max_tokens})
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response


def make_settings() -> Settings:
    return Settings(
        _env_file=None,
        ai_enabled=True,
        zhipu_api_key="unit-test-key",
        zhipu_model="fake-model",
    )


def seed_heart_rate(session_factory) -> None:
    with session_factory() as session:
        start = END - timedelta(days=59)
        for offset in range(60):
            add_daily_value(session, "heart_rate", start + timedelta(days=offset), 60.0)
        session.flush()
        rebuild_assessments(session, end_date=END)
        rebuild_scoring(session)
        session.commit()


def answer_json(*, summary: str, evidence_id: str = "E1", data_gaps: list[str] | None = None) -> str:
    return json.dumps(
        {
            "summary": {"text": summary, "evidence_ids": [evidence_id]},
            "observations": [{"text": "该指标在当前窗口的数据充分性见证据。", "evidence_ids": [evidence_id]}],
            "interpretation": [],
            "suggestions": [{"text": "继续保持规律记录。", "evidence_ids": []}],
            "data_gaps": data_gaps or [],
        },
        ensure_ascii=False,
    )


def test_weekly_summary_success_persists_audit_and_structured_answer(session_factory) -> None:
    seed_heart_rate(session_factory)
    provider = SequenceProvider([
        ChatResult(
            content=answer_json(
                summary="最近多数指标数据不足，只能作有限回顾。",
                data_gaps=["多个指标在当前窗口数据不足。"],
            ),
            usage={"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
            provider_request_id="req-1",
        )
    ])
    with session_factory() as session:
        row = AIService(session, make_settings(), provider).generate_weekly_summary("7")
        assert row.status == "success"
        assert row.insight_type == "weekly_summary"
        assert row.model_id == "fake-model"
        assert row.prompt_version == "weekly-summary-v3"
        assert row.period_end == END
        assert row.assessment_id is not None
        assert row.text is not None and "摘要" in row.text and "数据不足" in row.text
        evidence = row.evidence_json
        assert evidence["request_status"] == "success"
        assert evidence["usage"]["total_tokens"] == 15
        assert evidence["provider_request_ids"] == ["req-1"]
        assert evidence["structured_answer"]["summary"]["text"].startswith("最近")
        assert [call["name"] for call in evidence["tool_calls"][:2]] == ["get_v3_scoring", "get_health_assessment"]
        assert evidence["tool_calls"][0]["origin"] == "backend_prefetch"
        assert "E1" in evidence["evidence"]
        assert "unit-test-key" not in json.dumps(evidence, ensure_ascii=False)
        assert "metadata_json" not in json.dumps(evidence, ensure_ascii=False)
        assert session.scalar(select(func.count(HealthInsight.id))) == 1
    assert provider.calls[0]["tools"]
    assert any(spec["function"]["name"] == "execute_sql" for spec in provider.calls[0]["tools"]) is False
    prompt_text = json.dumps(provider.calls[0]["messages"], ensure_ascii=False)
    assert "unit-test-key" not in prompt_text
    for marker in ("<HealthData", "<?xml", "trkpt", "metadata_json", "source_name", "device_hardware", "gpx", "ecg"):
        assert marker not in prompt_text


def test_metric_trend_success_uses_initial_metric_and_coverage_evidence(session_factory) -> None:
    seed_heart_rate(session_factory)
    provider = SequenceProvider([
        ChatResult(content=answer_json(summary="当前中位数 60.0 bpm，与参考周期相同。"))
    ])
    with session_factory() as session:
        row = AIService(session, make_settings(), provider).explain_metric("heart_rate", "30")
    assert row.status == "success"
    assert row.insight_type == "metric_trend"
    assert row.metric == "heart_rate"
    assert row.prompt_version == "metric-trend-v3"
    assert row.text is not None
    evidence = row.evidence_json
    assert evidence["structured_answer"]["summary"]["text"] == "当前中位数 60.0 bpm，与参考周期相同。"
    assert set(evidence["evidence"]) == {"E1", "E2"}
    assert [call["name"] for call in evidence["tool_calls"]] == ["get_metric_summary", "get_data_coverage"]


def test_question_answering_can_use_only_an_allowlisted_tool_then_answer(session_factory) -> None:
    seed_heart_rate(session_factory)
    tool_call = {
        "id": "call-1",
        "type": "function",
        "function": {
            "name": "get_metric_summary",
            "arguments": json.dumps({"metric": "heart_rate", "window": "30"}),
        },
    }
    provider = SequenceProvider([
        ChatResult(content=None, tool_calls=[tool_call]),
        ChatResult(content=answer_json(summary="当前心率中位数 60.0 bpm，参考周期一致。")),
    ])
    with session_factory() as session:
        row = AIService(session, make_settings(), provider).answer_question(
            "我的邮箱 test@example.com，30 天心率怎么样？"
        )
    assert row.status == "success"
    assert row.insight_type == "health_qa"
    assert row.prompt_version == "health-qa-v3"
    evidence = row.evidence_json
    assert evidence["question_sha256"]
    assert "test@example.com" not in (evidence["question_redacted"] or "")
    assert "[email已隐藏]" in (evidence["question_redacted"] or "")
    assert evidence["tool_calls"][-1]["origin"] == "model"
    assert evidence["tool_calls"][-1]["name"] == "get_metric_summary"
    assert "E1" in evidence["evidence"]
    assert any(
        message.get("role") == "tool" and "E1" in message.get("content", "")
        for message in provider.calls[1]["messages"]
    )


def test_ai_disabled_and_not_configured_are_explicit_without_audit_rows(session_factory) -> None:
    with session_factory() as session:
        disabled = Settings(_env_file=None, ai_enabled=False)
        with pytest.raises(AIError) as exc:
            AIService(session, disabled, None).generate_weekly_summary()
        assert exc.value.code == "ai_disabled"
        assert exc.value.status_code == 503
        assert "非 AI" in exc.value.message

        not_configured = Settings(_env_file=None, ai_enabled=True, zhipu_model="x")
        with pytest.raises(AIError) as exc:
            AIService(session, not_configured, None).generate_weekly_summary()
        assert exc.value.code == "ai_not_configured"
        assert "非 AI" in exc.value.message
        assert session.scalar(select(func.count(HealthInsight.id))) == 0


def test_timeout_records_failed_audit_and_raises_safe_error(session_factory) -> None:
    seed_heart_rate(session_factory)
    timeout = AIError("ai_timeout", "AI 服务响应超时，已保留非 AI 趋势分析；请稍后重试。", status_code=504)
    provider = SequenceProvider([timeout])
    with session_factory() as session:
        with pytest.raises(AIError) as exc:
            AIService(session, make_settings(), provider).generate_weekly_summary("7")
        assert exc.value.code == "ai_timeout"
        assert exc.value.audit_insight_id > 0
        row = session.get(HealthInsight, exc.value.audit_insight_id)
        assert row is not None
        assert row.status == "failed"
        assert row.text is None
        assert row.error_message == timeout.message
        assert row.evidence_json["request_status"] == "failed"
        assert row.evidence_json["error_code"] == "ai_timeout"
        assert row.evidence_json["model_id"] == "fake-model"
        assert row.prompt_version == "weekly-summary-v3"


def test_invalid_output_and_safety_rejection_are_not_persisted_as_success(session_factory) -> None:
    seed_heart_rate(session_factory)
    bad_json = SequenceProvider([ChatResult(content="not JSON")])
    with session_factory() as session:
        with pytest.raises(AIError) as exc:
            AIService(session, make_settings(), bad_json).explain_metric("heart_rate", "30")
        assert exc.value.code == "ai_invalid_output"
        assert exc.value.audit_insight_id > 0
        row = session.get(HealthInsight, exc.value.audit_insight_id)
        assert row is not None and row.status == "failed"

    leak = SequenceProvider([
        ChatResult(content=answer_json(summary="<?xml version=\"1.0\"?>"))
    ])
    with session_factory() as session:
        with pytest.raises(AIError) as exc:
            AIService(session, make_settings(), leak).explain_metric("heart_rate", "30")
        assert exc.value.code == "ai_safety_rejected"
        row = session.get(HealthInsight, exc.value.audit_insight_id)
        assert row is not None and row.status == "failed"


def test_a_reply_about_the_readers_health_is_kept_however_it_is_worded(session_factory) -> None:
    """What the model says about the reader's health is not the backend's to
    judge: it used to be rejected for containing a diagnostic or causal word,
    and the reader saw an error instead of the answer."""
    seed_heart_rate(session_factory)
    wording = SequenceProvider([
        ChatResult(content=answer_json(summary="这一周睡眠不足可能导致静息心率升高。"))
    ])
    with session_factory() as session:
        row = AIService(session, make_settings(), wording).explain_metric("heart_rate", "30")
        assert row.status == "success"
        assert "导致" in (row.text or "")


def test_weekly_summary_requires_data_gaps_when_overview_is_insufficient(session_factory) -> None:
    seed_heart_rate(session_factory)
    missing_gaps = SequenceProvider([
        ChatResult(content=answer_json(summary="最近 7 天指标整体正常。", data_gaps=[]))
    ])
    with session_factory() as session:
        with pytest.raises(AIError) as exc:
            AIService(session, make_settings(), missing_gaps).generate_weekly_summary("7")
        assert exc.value.code == "ai_invalid_output"
        row = session.get(HealthInsight, exc.value.audit_insight_id)
        assert row is not None and row.status == "failed"


def test_scrub_question_removes_obvious_pii_and_secret_values() -> None:
    text = "我叫张三，邮箱 a@example.com，电话 13800138000，坐标 23.123456,112.123456，key secret-key-value"
    redacted = scrub_question(text, secret_values=["secret-key-value"])
    for value in ("张三", "a@example.com", "13800138000", "23.123456,112.123456", "secret-key-value"):
        assert value not in redacted
    assert "[email已隐藏]" in redacted
    assert "[电话已隐藏]" in redacted
    assert "[坐标已隐藏]" in redacted
    assert "[密钥已隐藏]" in redacted
