from app.core.config import Settings, get_settings


def test_default_settings_are_safe() -> None:
    settings = Settings(_env_file=None)
    assert settings.app_name == "Personal Health Intelligence"
    assert settings.ai_enabled is False
    assert settings.cors_origin_list == [
        "http://127.0.0.1:5173",
        "http://localhost:5173",
    ]


def test_cors_origins_are_trimmed() -> None:
    settings = Settings(_env_file=None, cors_origins="https://a.example, https://b.example ")
    assert settings.cors_origin_list == ["https://a.example", "https://b.example"]


def test_get_settings_is_cached() -> None:
    get_settings.cache_clear()
    assert get_settings() is get_settings()
    get_settings.cache_clear()
