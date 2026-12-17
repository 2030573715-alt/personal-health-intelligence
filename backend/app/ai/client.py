from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

import httpx

from app.ai.errors import (
    AIError,
    MODEL_BUSY_MESSAGE,
    QUOTA_MESSAGE,
    RATE_LIMIT_MESSAGE,
    TIMEOUT_MESSAGE,
    UPSTREAM_MESSAGE,
)
from app.ai.rate_limit import RateLimitExceeded, SlidingWindowRateLimiter
from app.core.config import Settings


@dataclass(slots=True)
class ChatResult:
    content: str | None
    tool_calls: list[dict[str, Any]] = field(default_factory=list)
    usage: dict[str, Any] | None = None
    provider_request_id: str | None = None
    finish_reason: str | None = None


class ZhipuClient:
    """Small OpenAI-compatible Zhipu chat-completions client.

    Only the configured endpoint is called.  No call is made unless the
    caller (the AI service) has already checked AI_ENABLED/key/model.  The API
    key is kept in the client and never logged or returned.
    """

    def __init__(
        self,
        *,
        api_key: str,
        base_url: str,
        model: str,
        timeout: float = 60.0,
        max_retries: int = 2,
        backoff_seconds: float = 1.0,
        rate_limiter: SlidingWindowRateLimiter | None = None,
        thinking: str = "disabled",
        transport: httpx.BaseTransport | None = None,
        http_client: httpx.Client | None = None,
    ) -> None:
        self._api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout
        self.max_retries = max_retries
        self.backoff_seconds = backoff_seconds
        self.thinking = thinking
        self.rate_limiter = rate_limiter or SlidingWindowRateLimiter(6)
        self._http = http_client or httpx.Client(timeout=timeout, transport=transport)

    @classmethod
    def from_settings(cls, settings: Settings) -> "ZhipuClient":
        key = settings.zhipu_api_key_value
        if not key or not settings.zhipu_model.strip():
            raise AIError(
                "ai_not_configured",
                "AI 服务尚未完成后端配置（API Key 或模型 ID 缺失）；非 AI 功能仍可使用。",
                status_code=503,
            )
        return cls(
            api_key=key,
            base_url=settings.zhipu_base_url,
            model=settings.zhipu_model.strip(),
            timeout=settings.ai_request_timeout,
            max_retries=settings.ai_max_retries,
            backoff_seconds=settings.ai_retry_backoff_seconds,
            rate_limiter=SlidingWindowRateLimiter(settings.ai_rate_limit_per_minute),
            thinking=settings.ai_thinking,
        )

    def close(self) -> None:
        self._http.close()

    @property
    def endpoint(self) -> str:
        return f"{self.base_url}/chat/completions"

    def _provider_code(self, payload: Any) -> str | None:
        if isinstance(payload, dict):
            error = payload.get("error")
            if isinstance(error, dict) and error.get("code") is not None:
                return str(error.get("code"))
        return None

    def _message(self, payload: Any) -> str:
        if isinstance(payload, dict):
            error = payload.get("error")
            if isinstance(error, dict):
                message = error.get("message")
                if isinstance(message, str):
                    return message[:500]
        return ""

    def _retry_after(self, response: httpx.Response, default: float | None = None) -> float | None:
        raw = response.headers.get("retry-after")
        if raw:
            try:
                return max(0.0, float(raw))
            except ValueError:
                pass
        return default

    def _raise_for_response(self, response: httpx.Response, payload: Any) -> None:
        status = response.status_code
        if 200 <= status < 300 and not (isinstance(payload, dict) and payload.get("error")):
            return
        code = self._provider_code(payload)
        message = self._message(payload)
        lowered = message.lower()
        quota_words = ("余额", "欠费", "额度", "quota", "insufficient", "balance")
        if status == 429 or code in {"1113", "1302", "1305", "1308", "quota_exceeded"}:
            if any(word in lowered for word in quota_words) or code in {"1113", "1308", "quota_exceeded"}:
                raise AIError(
                    "ai_quota_exhausted", QUOTA_MESSAGE,
                    status_code=503, retryable=False, provider_code=code,
                )
            if code == "1305":
                raise AIError(
                    "ai_model_busy", MODEL_BUSY_MESSAGE,
                    status_code=503, retryable=False, provider_code=code,
                    retry_after_seconds=self._retry_after(response),
                )
            raise AIError(
                "ai_rate_limited", RATE_LIMIT_MESSAGE,
                status_code=429, retryable=False, provider_code=code,
                retry_after_seconds=self._retry_after(response),
            )
        if status in (401, 403):
            raise AIError(
                "ai_auth_error",
                "AI 服务认证失败；请检查后端配置，非 AI 功能仍可使用。",
                status_code=503, retryable=False, provider_code=code,
            )
        if status in (408, 504):
            raise AIError("ai_timeout", TIMEOUT_MESSAGE, status_code=504, retryable=True, provider_code=code)
        if status >= 500:
            raise AIError("ai_upstream_error", UPSTREAM_MESSAGE, status_code=503, retryable=True, provider_code=code)
        raise AIError(
            "ai_bad_request",
            "AI 请求未通过服务端校验（模型/地址配置或参数错误）；非 AI 功能仍可使用。",
            status_code=503, retryable=False, provider_code=code,
        )

    @staticmethod
    def _content_text(content: Any) -> str:
        if content is None:
            return ""
        if isinstance(content, str):
            return content
        if isinstance(content, list):
            parts: list[str] = []
            for item in content:
                if isinstance(item, dict) and isinstance(item.get("text"), str):
                    parts.append(item["text"])
            return "\n".join(parts)
        return str(content)

    def complete(
        self,
        messages: list[dict[str, Any]],
        *,
        tools: list[dict[str, Any]] | None = None,
        max_tokens: int = 800,
        temperature: float = 0.2,
    ) -> ChatResult:
        """Call chat/completions with timeout, retry, and local rate limiting."""

        payload: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if tools:
            payload["tools"] = tools
        # GLM-4.7 defaults to thinking enabled.  For short evidence-grounded JSON
        # health summaries we disable it unless the deployment explicitly asks
        # for it (or uses a model that requires the provider default).
        if self.thinking != "default":
            payload["thinking"] = {"type": self.thinking}

        last_error: AIError | None = None
        for attempt in range(self.max_retries + 1):
            try:
                self.rate_limiter.acquire()
            except RateLimitExceeded as exc:
                raise AIError(
                    "ai_local_rate_limit",
                    RATE_LIMIT_MESSAGE,
                    status_code=429,
                    retryable=False,
                    retry_after_seconds=exc.retry_after_seconds,
                ) from exc
            try:
                response = self._http.post(
                    self.endpoint,
                    json=payload,
                    headers={
                        "Authorization": f"Bearer {self._api_key}",
                        "Content-Type": "application/json",
                    },
                    timeout=self.timeout,
                )
            except httpx.TimeoutException as exc:
                last_error = AIError("ai_timeout", TIMEOUT_MESSAGE, status_code=504, retryable=True)
                error: AIError = last_error
            except httpx.HTTPError as exc:
                last_error = AIError("ai_network_error", UPSTREAM_MESSAGE, status_code=503, retryable=True)
                error = last_error
            else:
                try:
                    body = response.json()
                except ValueError as exc:
                    raise AIError("ai_invalid_response", UPSTREAM_MESSAGE, status_code=503, retryable=True) from exc
                try:
                    self._raise_for_response(response, body)
                except AIError as exc:
                    last_error = exc
                    error = exc
                else:
                    choices = body.get("choices") if isinstance(body, dict) else None
                    if not isinstance(choices, list) or not choices:
                        last_error = AIError("ai_invalid_response", UPSTREAM_MESSAGE, status_code=503, retryable=True)
                        error = last_error
                    else:
                        message = choices[0].get("message") if isinstance(choices[0], dict) else None
                        if not isinstance(message, dict):
                            last_error = AIError("ai_invalid_response", UPSTREAM_MESSAGE, status_code=503, retryable=True)
                            error = last_error
                        else:
                            calls = message.get("tool_calls")
                            if not isinstance(calls, list):
                                calls = []
                            return ChatResult(
                                content=self._content_text(message.get("content")) or None,
                                tool_calls=calls,
                                usage=body.get("usage") if isinstance(body.get("usage"), dict) else None,
                                provider_request_id=body.get("id") if isinstance(body.get("id"), str) else None,
                                finish_reason=choices[0].get("finish_reason") if isinstance(choices[0].get("finish_reason"), str) else None,
                            )
            if not error.retryable or attempt >= self.max_retries:
                raise error
            delay = self.backoff_seconds * (2 ** attempt)
            if error.retry_after_seconds is not None:
                delay = max(delay, error.retry_after_seconds)
            if delay > 0:
                time.sleep(delay)
        raise last_error or AIError("ai_upstream_error", UPSTREAM_MESSAGE, status_code=503)
