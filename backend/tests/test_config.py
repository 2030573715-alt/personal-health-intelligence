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


def test_ai_defaults_are_safe_and_api_key_is_masked() -> None:
    from pydantic import SecretStr

    settings = Settings(_env_file=None, ai_enabled=True, zhipu_api_key="very-secret-key", zhipu_model="configured-model")
    assert settings.ai_configured is True
    assert settings.zhipu_api_key_value == "very-secret-key"
    assert isinstance(settings.zhipu_api_key, SecretStr)
    assert "very-secret-key" not in repr(settings)
    assert "very-secret-key" not in settings.model_dump_json()

    disabled = Settings(_env_file=None, ai_enabled=False, zhipu_api_key="very-secret-key", zhipu_model="configured-model")
    assert disabled.ai_configured is False
    missing_model = Settings(_env_file=None, ai_enabled=True, zhipu_api_key="very-secret-key")
    assert missing_model.ai_configured is False
    assert Settings(_env_file=None).ai_configured is False
