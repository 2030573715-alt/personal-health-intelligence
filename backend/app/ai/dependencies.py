from __future__ import annotations

from functools import lru_cache

from app.ai.client import ZhipuClient
from app.core.config import Settings, get_settings


def get_ai_settings() -> Settings:
    return get_settings()


@lru_cache
def _cached_ai_provider() -> ZhipuClient | None:
    settings = get_settings()
    if not settings.ai_configured:
        return None
    return ZhipuClient.from_settings(settings)


def get_ai_provider() -> ZhipuClient | None:
    """Lazy singleton: no network/client construction unless AI is configured."""

    return _cached_ai_provider()
