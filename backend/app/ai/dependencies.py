from __future__ import annotations

from functools import lru_cache

from app.ai.client import ZhipuClient
from app.ai.runtime_settings import apply_overrides
from app.core.config import Settings, get_settings


def get_ai_settings() -> Settings:
    """The settings in force: what the page has written over what `.env` has."""
    return apply_overrides(get_settings())


@lru_cache
def _cached_ai_provider() -> ZhipuClient | None:
    settings = get_ai_settings()
    if not settings.ai_configured:
        return None
    return ZhipuClient.from_settings(settings)


def get_ai_provider() -> ZhipuClient | None:
    """Lazy singleton: no network/client construction unless AI is configured."""

    return _cached_ai_provider()


def reset_ai_provider() -> None:
    """Forget the client built from the old settings.

    The client holds the key and the address it was built with, so a change
    from the page does not reach the next request until this is called. The
    old client is closed rather than left holding a socket.
    """
    client = _cached_ai_provider.cache_info()
    if client.currsize:
        # the cache holds at most one client; take it out and close it
        try:
            stale = _cached_ai_provider()
        except Exception:  # pragma: no cover - a failed build caches nothing
            stale = None
        if stale is not None:
            stale.close()
    _cached_ai_provider.cache_clear()
