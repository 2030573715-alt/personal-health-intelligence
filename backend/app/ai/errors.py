from __future__ import annotations


class AIError(Exception):
    """Expected AI-path error with a stable, user-safe code.

    Provider response bodies and the API key must never be used as the
    user-facing message or written to logs.  ``provider_code`` is retained for
    the local audit row only.
    """

    def __init__(
        self,
        code: str,
        message: str,
        *,
        status_code: int = 503,
        retryable: bool = False,
        retry_after_seconds: float | None = None,
        provider_code: str | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.retryable = retryable
        self.retry_after_seconds = retry_after_seconds
        self.provider_code = provider_code


RATE_LIMIT_MESSAGE = "AI 请求较频繁，请稍后重试；当前仍可查看每日指标、基线和趋势评估。"
MODEL_BUSY_MESSAGE = "AI 模型当前访问量较大，请稍后重试；当前仍可查看每日指标、基线和趋势评估。"
DISABLED_MESSAGE = "AI 功能未启用；非 AI 的每日指标、基线和趋势评估仍可正常查看。"
NOT_CONFIGURED_MESSAGE = "AI 服务尚未完成后端配置（API Key 或模型 ID 缺失）；非 AI 功能仍可使用。"
TIMEOUT_MESSAGE = "AI 服务响应超时，已保留非 AI 趋势分析；请稍后重试。"
QUOTA_MESSAGE = "AI 服务额度暂不可用，已保留非 AI 趋势分析；请检查账户额度或稍后重试。"
UPSTREAM_MESSAGE = "AI 服务暂不可用，已保留非 AI 趋势分析；请稍后重试。"
INVALID_OUTPUT_MESSAGE = "AI 返回内容未通过格式/证据校验，未予采用；非 AI 趋势分析仍可使用。"
SAFETY_MESSAGE = "AI 返回内容包含不适合展示的医疗或因果断言，已拒绝；非 AI 趋势分析仍可使用。"
