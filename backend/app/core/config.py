from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]
ENV_FILE = PROJECT_ROOT / ".env"


class Settings(BaseSettings):
    """Application settings loaded from environment / project .env file."""

    app_name: str = "Personal Health Intelligence"
    app_version: str = "0.1.0"
    environment: str = "development"
    log_level: str = "INFO"
    api_v1_prefix: str = "/api/v1"

    database_url: str = "sqlite:///../data/phi.db"
    cors_origins: str = "http://127.0.0.1:5173,http://localhost:5173"

    ai_enabled: bool = False
    zhipu_api_key: SecretStr | None = None
    zhipu_base_url: str = "https://open.bigmodel.cn/api/paas/v4/"
    zhipu_model: str = ""
    ai_request_timeout: float = Field(default=60.0, gt=0, le=120)
    ai_max_retries: int = Field(default=2, ge=0, le=5)
    ai_retry_backoff_seconds: float = Field(default=1.0, ge=0, le=30)
    ai_rate_limit_per_minute: int = Field(default=6, ge=1, le=60)
    ai_max_output_tokens: int = Field(default=1600, ge=64, le=4096)
    ai_thinking: Literal["default", "enabled", "disabled"] = "disabled"

    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def zhipu_api_key_value(self) -> str | None:
        if self.zhipu_api_key is None:
            return None
        value = self.zhipu_api_key.get_secret_value().strip()
        return value or None

    @property
    def ai_configured(self) -> bool:
        return bool(
            self.ai_enabled
            and self.zhipu_api_key_value
            and self.zhipu_model.strip()
            and self.zhipu_base_url.strip()
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
