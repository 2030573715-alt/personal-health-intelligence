from __future__ import annotations

import json
from datetime import date, timedelta

from sqlalchemy import func, select

from app.ai.client import ChatResult
from app.ai.dependencies import get_ai_provider, get_ai_settings
from app.ai.errors import AIError
from app.core.config import Settings
from app.main import app
from app.models.health_insight import HealthInsight
from tests.ai_fixtures import (
    END,
    SequenceProvider,
    answer_json,
    make_ai_settings,
    seed_heart_rate,
)


def use_ai(provider, settings=None) -> None:
    app.dependency_overrides[get_ai_settings] = lambda: settings or make_ai_settings()
    app.dependency_overrides[get_ai_provider] = lambda: provider


def test_ai_disabled_returns_clear_degradation_and_non_ai_still_works(session_factory, api_client) -> None:
    # Explicit disabled settings keep this test independent from a developer's local .env.
    use_ai(None, settings=Settings(_env_file=None, ai_enabled=False))
    seed_heart_rate(session_factory)
    assert api_client.get("/api/v1/assessments/overview?window=30").status_code == 200
    assert api_client.get("/api/v1/metrics/heart_rate/series?window=30").status_code == 200

    status = api_client.get("/api/v1/ai/status")
    assert status.status_code == 200
    assert status.json()["enabled"] is False
    assert status.json()["configured"] is False

    response = api_client.post("/api/v1/ai/insights/generate", json={"kind": "weekly_summary"})
    assert response.status_code == 503
    body = response.json()["error"]
    assert body["code"] == "ai_disabled"
    assert "非 AI" in body["message"]
    assert "fallback" in body["details"]
    assert api_client.post("/api/v1/ai/chat", json={"question": "我最近怎么样？"}).status_code == 503

    with session_factory() as session:
        assert session.scalar(select(func.count(HealthInsight.id))) == 0

    assert api_client.post(
        "/api/v1/ai/insights/generate", json={"kind": "weekly_summary", "window": "30"}
    ).status_code == 422
    assert api_client.post(
        "/api/v1/ai/insights/generate", json={"kind": "metric_trend"}
    ).status_code == 422
    assert api_client.post(
        "/api/v1/ai/insights/generate", json={"kind": "metric_trend", "metric": "not_a_metric"}
    ).status_code == 404


def test_generate_weekly_and_metric_trend_return_structured_answers(session_factory, api_client) -> None:
    seed_heart_rate(session_factory)
    provider = SequenceProvider([
        ChatResult(
            content=answer_json(
                summary="最近 7 天多数指标数据不足，只能作有限回顾。",
                data_gaps=["多个指标在当前窗口数据不足。"],
            ),
            usage={"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
            provider_request_id="req-weekly",
        ),
        ChatResult(content=answer_json(summary="当前中位数 60.0 bpm，与参考周期相同。"), provider_request_id="req-metric"),
    ])
    use_ai(provider)

    weekly = api_client.post("/api/v1/ai/insights/generate", json={"kind": "weekly_summary"})
    assert weekly.status_code == 201, weekly.text
    weekly_body = weekly.json()
    assert weekly_body["status"] == "success"
    assert weekly_body["insight_type"] == "weekly_summary"
    assert weekly_body["model_id"] == "fake-model"
    assert weekly_body["prompt_version"] == "weekly-summary-v1"
    assert weekly_body["structured_answer"]["summary"]["text"].startswith("最近 7 天")
    assert weekly_body["evidence_json"]["request_status"] == "success"
    assert "E1" in weekly_body["evidence_json"]["evidence"]
    assert "unit-test-key" not in json.dumps(weekly_body, ensure_ascii=False)

    metric = api_client.post(
        "/api/v1/ai/insights/generate",
        json={"kind": "metric_trend", "metric": "heart_rate", "window": "30"},
    )
    assert metric.status_code == 201, metric.text
    metric_body = metric.json()
    assert metric_body["insight_type"] == "metric_trend"
    assert metric_body["metric"] == "heart_rate"
    assert metric_body["prompt_version"] == "metric-trend-v1"
    assert len(metric_body["evidence_json"]["evidence"]) == 2

    listing = api_client.get("/api/v1/insights?status=success")
    assert listing.status_code == 200
    assert listing.json()["total"] == 2
    detail = api_client.get(f"/api/v1/insights/{weekly_body['id']}")
    assert detail.status_code == 200
    assert detail.json()["structured_answer"]["summary"]["text"].startswith("最近 7 天")

    status = api_client.get("/api/v1/ai/status")
    assert status.json()["enabled"] is True
    assert status.json()["configured"] is True
    assert status.json()["model_id"] == "fake-model"
    assert "unit-test-key" not in status.text
    assert api_client.get("/api/v1/assessments/overview?window=30").status_code == 200


def test_chat_can_call_tool_then_return_validated_answer(session_factory, api_client) -> None:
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
    use_ai(provider)
    response = api_client.post(
        "/api/v1/ai/chat",
        json={"question": "我的邮箱 test@example.com，30 天心率怎么样？"},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["text"].startswith("摘要")
    assert body["structured_answer"]["summary"]["text"].startswith("当前心率")
    assert body["model_id"] == "fake-model"
    assert body["prompt_version"] == "health-qa-v1"
    with session_factory() as session:
        row = session.get(HealthInsight, body["insight_id"])
        assert row is not None
        assert row.insight_type == "health_qa"
        assert "test@example.com" not in row.evidence_json["question_redacted"]
        assert row.evidence_json["tool_calls"][-1]["name"] == "get_metric_summary"


def test_timeout_and_invalid_output_return_degraded_errors_with_audit(session_factory, api_client) -> None:
    seed_heart_rate(session_factory)
    timeout = AIError("ai_timeout", "AI 服务响应超时，已保留非 AI 趋势分析；请稍后重试。", status_code=504)
    use_ai(SequenceProvider([timeout]))
    response = api_client.post("/api/v1/ai/chat", json={"question": "30 天心率怎么样？"})
    assert response.status_code == 504
    body = response.json()["error"]
    assert body["code"] == "ai_timeout"
    assert body["details"]["fallback"]
    audit_id = body["details"]["audit_insight_id"]
    with session_factory() as session:
        row = session.get(HealthInsight, audit_id)
        assert row is not None and row.status == "failed"

    assert api_client.get("/api/v1/assessments/overview?window=30").status_code == 200

    use_ai(SequenceProvider([ChatResult(content="not JSON")]))
    response = api_client.post(
        "/api/v1/ai/insights/generate",
        json={"kind": "metric_trend", "metric": "heart_rate", "window": "30"},
    )
    assert response.status_code == 502
    assert response.json()["error"]["code"] == "ai_invalid_output"
    assert response.json()["error"]["details"]["audit_insight_id"] is not None
