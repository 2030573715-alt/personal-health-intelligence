from __future__ import annotations

import json

import httpx
import pytest

from app.ai.client import ChatResult, ZhipuClient
from app.ai.errors import AIError
from app.ai.rate_limit import RateLimitExceeded, SlidingWindowRateLimiter


def make_client(handler, *, max_retries=0, rate_limiter=None, timeout=1.0):
    return ZhipuClient(
        api_key="unit-test-key",
        base_url="https://example.invalid/api/paas/v4/",
        model="model-from-config",
        timeout=timeout,
        max_retries=max_retries,
        backoff_seconds=0.0,
        rate_limiter=rate_limiter or SlidingWindowRateLimiter(100),
        transport=httpx.MockTransport(handler),
    )


def success_response(content: str | None = "OK", tool_calls=None):
    message = {"role": "assistant", "content": content}
    if tool_calls:
        message["tool_calls"] = tool_calls
    return {
        "id": "provider-request-1",
        "choices": [{"message": message, "finish_reason": "stop"}],
        "usage": {"prompt_tokens": 12, "completion_tokens": 3, "total_tokens": 15},
    }


def test_complete_uses_configured_url_model_auth_and_tools() -> None:
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["auth"] = request.headers.get("authorization")
        captured["path"] = request.url.path
        captured["body"] = json.loads(request.content)
        return httpx.Response(200, json=success_response("hello"))

    client = make_client(handler)
    result = client.complete(
        [{"role": "user", "content": "hello"}],
        tools=[{"type": "function", "function": {"name": "x", "parameters": {"type": "object"}}}],
        max_tokens=123,
    )
    assert captured["auth"] == "Bearer unit-test-key"
    assert captured["path"] == "/api/paas/v4/chat/completions"
    assert captured["body"]["model"] == "model-from-config"
    assert captured["body"]["stream"] is False
    assert captured["body"]["max_tokens"] == 123
    assert captured["body"]["tools"][0]["function"]["name"] == "x"
    assert captured["body"]["thinking"] == {"type": "disabled"}
    assert result.content == "hello"
    assert result.usage["total_tokens"] == 15
    assert result.provider_request_id == "provider-request-1"
    client.close()


def test_complete_preserves_tool_calls() -> None:
    tool_calls = [
        {
            "id": "call_1",
            "type": "function",
            "function": {"name": "get_metric_summary", "arguments": '{"metric":"heart_rate","window":"30"}'},
        }
    ]

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=success_response(content=None, tool_calls=tool_calls))

    client = make_client(handler)
    result = client.complete([{"role": "user", "content": "hi"}])
    assert isinstance(result, ChatResult)
    assert result.content is None
    assert result.tool_calls == tool_calls
    client.close()


def test_retries_5xx_then_succeeds() -> None:
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        if calls["n"] == 1:
            return httpx.Response(503, json={"error": {"code": "500", "message": "temporary"}})
        return httpx.Response(200, json=success_response("recovered"))

    client = make_client(handler, max_retries=2)
    assert client.complete([{"role": "user", "content": "hi"}]).content == "recovered"
    assert calls["n"] == 2
    client.close()


def test_timeout_is_clear_and_retried() -> None:
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        raise httpx.ReadTimeout("too slow", request=request)

    client = make_client(handler, max_retries=1)
    with pytest.raises(AIError) as exc:
        client.complete([{"role": "user", "content": "hi"}])
    assert exc.value.code == "ai_timeout"
    assert exc.value.status_code == 504
    assert "非 AI" in exc.value.message
    assert calls["n"] == 2
    client.close()


def test_quota_exhausted_is_not_retried_and_has_safe_message() -> None:
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        return httpx.Response(429, json={"error": {"code": "1113", "message": "余额不足"}})

    client = make_client(handler, max_retries=2)
    with pytest.raises(AIError) as exc:
        client.complete([{"role": "user", "content": "hi"}])
    assert exc.value.code == "ai_quota_exhausted"
    assert exc.value.status_code == 503
    assert "额度" in exc.value.message
    assert "unit-test-key" not in exc.value.message
    assert calls["n"] == 1
    client.close()


def test_provider_busy_1305_is_not_retried_and_has_distinct_code() -> None:
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        return httpx.Response(429, json={"error": {"code": "1305", "message": "该模型当前访问量过大"}})

    client = make_client(handler, max_retries=2)
    with pytest.raises(AIError) as exc:
        client.complete([{"role": "user", "content": "hi"}])
    assert exc.value.code == "ai_model_busy"
    assert exc.value.provider_code == "1305"
    assert "访问量" in exc.value.message
    assert calls["n"] == 1
    client.close()


def test_provider_rate_limit_1302_is_not_retried() -> None:
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        return httpx.Response(429, json={"error": {"code": "1302", "message": "您的账户已达到速率限制"}})

    client = make_client(handler, max_retries=2)
    with pytest.raises(AIError) as exc:
        client.complete([{"role": "user", "content": "hi"}])
    assert exc.value.code == "ai_rate_limited"
    assert exc.value.provider_code == "1302"
    assert calls["n"] == 1
    client.close()


def test_authentication_error_is_not_retried() -> None:
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        return httpx.Response(401, json={"error": {"code": "401", "message": "bad key"}})

    client = make_client(handler, max_retries=2)
    with pytest.raises(AIError) as exc:
        client.complete([{"role": "user", "content": "hi"}])
    assert exc.value.code == "ai_auth_error"
    assert "unit-test-key" not in exc.value.message
    assert calls["n"] == 1
    client.close()


def test_local_rate_limit_and_recovery_after_window() -> None:
    now = [0.0]
    limiter = SlidingWindowRateLimiter(1, window_seconds=60, clock=lambda: now[0])
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        return httpx.Response(200, json=success_response("ok"))

    client = make_client(handler, rate_limiter=limiter)
    assert client.complete([{"role": "user", "content": "one"}]).content == "ok"
    with pytest.raises(AIError) as exc:
        client.complete([{"role": "user", "content": "two"}])
    assert exc.value.code == "ai_local_rate_limit"
    assert exc.value.retry_after_seconds is not None
    assert calls["n"] == 1
    now[0] = 61.0
    assert client.complete([{"role": "user", "content": "three"}]).content == "ok"
    assert calls["n"] == 2
    client.close()


def test_rate_limiter_rolling_window() -> None:
    now = [0.0]
    limiter = SlidingWindowRateLimiter(2, window_seconds=10, clock=lambda: now[0])
    limiter.acquire()
    limiter.acquire()
    with pytest.raises(RateLimitExceeded) as exc:
        limiter.acquire()
    assert 0 < exc.value.retry_after_seconds <= 10
    now[0] = 10.1
    limiter.acquire()
    now[0] = 21.0
    limiter.acquire()


def test_invalid_response_envelope_is_reported() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text="not json", headers={"content-type": "application/json"})

    client = make_client(handler)
    with pytest.raises(AIError) as exc:
        client.complete([{"role": "user", "content": "hi"}])
    assert exc.value.code == "ai_invalid_response"
    client.close()


def test_client_from_settings_uses_configured_model_url_timeout_and_limits() -> None:
    from app.core.config import Settings

    settings = Settings(
        _env_file=None,
        ai_enabled=True,
        zhipu_api_key="unit-test-key",
        zhipu_base_url="https://configured.example/v9/",
        zhipu_model="model-from-env",
        ai_request_timeout=7.5,
        ai_max_retries=3,
        ai_retry_backoff_seconds=0.25,
        ai_rate_limit_per_minute=2,
    )
    client = ZhipuClient.from_settings(settings)
    try:
        assert client.base_url == "https://configured.example/v9"
        assert client.model == "model-from-env"
        assert client.timeout == 7.5
        assert client.max_retries == 3
        assert client.backoff_seconds == 0.25
        assert client.rate_limiter.limit == 2
        assert client.thinking == "disabled"
        assert "unit-test-key" not in repr(client)
    finally:
        client.close()


def test_client_can_omit_thinking_for_provider_default() -> None:
    from app.core.config import Settings

    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(200, json=success_response("ok"))

    settings = Settings(
        _env_file=None,
        ai_enabled=True,
        zhipu_api_key="unit-test-key",
        zhipu_model="configured-model",
        ai_thinking="default",
    )
    client = ZhipuClient.from_settings(settings)
    client._http = httpx.Client(transport=httpx.MockTransport(handler), timeout=settings.ai_request_timeout)
    client.complete([{"role": "user", "content": "hi"}])
    assert "thinking" not in captured["body"]
    client.close()


def test_client_from_settings_requires_key_and_model() -> None:
    from app.core.config import Settings

    with pytest.raises(AIError) as exc:
        ZhipuClient.from_settings(Settings(_env_file=None, ai_enabled=True, zhipu_api_key="x"))
    assert exc.value.code == "ai_not_configured"
