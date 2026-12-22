from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.ai import runtime_settings
from app.ai.dependencies import reset_ai_provider
from app.core.config import Settings
from app.main import app


@pytest.fixture(autouse=True)
def store(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Every test writes to a throwaway store, never the real one."""
    path = tmp_path / "ai_settings.json"
    monkeypatch.setattr(runtime_settings, "STORE_PATH", path)
    reset_ai_provider()
    yield path
    reset_ai_provider()


def env_settings(**overrides) -> Settings:
    return Settings(_env_file=None, ai_enabled=True, zhipu_api_key="env-key-1234", zhipu_model="env-model", **overrides)


def test_read_store_is_empty_when_the_page_never_wrote_anything(store: Path) -> None:
    assert runtime_settings.read_store() == {}


def test_read_store_ignores_a_file_that_is_not_json(store: Path) -> None:
    store.write_text("not json", encoding="utf-8")
    assert runtime_settings.read_store() == {}


def test_read_store_keeps_only_the_fields_the_page_may_write(store: Path) -> None:
    store.write_text(json.dumps({"model": "m", "secret": "x"}), encoding="utf-8")
    assert runtime_settings.read_store() == {"model": "m"}


def test_env_settings_are_untouched_when_there_is_no_store(store: Path) -> None:
    settings = env_settings()
    assert runtime_settings.apply_overrides(settings) is settings


def test_what_the_page_wrote_wins_over_env(store: Path) -> None:
    runtime_settings.write_store(
        {"enabled": False, "base_url": "https://page.example/v4/", "model": "page-model", "api_key": "page-key"}
    )
    settings = runtime_settings.apply_overrides(env_settings())
    assert settings.ai_enabled is False
    assert settings.zhipu_base_url == "https://page.example/v4/"
    assert settings.zhipu_model == "page-model"
    assert settings.zhipu_api_key_value == "page-key"


def test_a_store_without_a_key_leaves_env_key_in_force(store: Path) -> None:
    runtime_settings.write_store({"enabled": True, "base_url": "https://page.example/v4/", "model": "page-model"})
    settings = runtime_settings.apply_overrides(env_settings())
    assert settings.zhipu_api_key_value == "env-key-1234"
    assert settings.ai_configured is True


def test_an_empty_key_in_the_store_means_there_is_none(store: Path) -> None:
    runtime_settings.write_store({"enabled": True, "base_url": "https://page.example/v4/", "model": "m", "api_key": ""})
    settings = runtime_settings.apply_overrides(env_settings())
    assert settings.zhipu_api_key_value is None
    assert settings.ai_configured is False


def test_the_store_is_written_atomically_and_kept_private(store: Path) -> None:
    runtime_settings.write_store({"model": "m"})
    assert store.exists()
    assert store.stat().st_mode & 0o077 == 0, "the file holds a key: only its owner may read it"
    assert list(store.parent.glob("*.tmp")) == [], "no temporary file is left behind"


def test_clear_store_falls_back_to_env(store: Path) -> None:
    runtime_settings.write_store({"model": "m"})
    runtime_settings.clear_store()
    assert not store.exists()
    assert runtime_settings.read_store() == {}


def test_clearing_a_store_that_is_not_there_is_not_an_error(store: Path) -> None:
    runtime_settings.clear_store()


@pytest.mark.parametrize(
    ("key", "expected"),
    [(None, None), ("", None), ("abc", "…"), ("abcdefgh", "…efgh")],
)
def test_key_hint_never_shows_more_than_the_last_four_characters(key: str | None, expected: str | None) -> None:
    hint = runtime_settings.key_hint(key)
    assert hint == expected
    if key and len(key) > 4:
        assert key not in hint


def test_key_source_names_where_the_key_comes_from(store: Path) -> None:
    settings = env_settings()
    assert runtime_settings.key_source(settings) == "env"
    runtime_settings.write_store({"api_key": "page-key"})
    assert runtime_settings.key_source(settings) == "page"
    runtime_settings.write_store({"api_key": ""})
    assert runtime_settings.key_source(settings) == "none"


# ── the endpoints ────────────────────────────────────────────────────────


def test_settings_never_carry_the_key(client, store: Path) -> None:
    runtime_settings.write_store(
        {"enabled": True, "base_url": "https://page.example/v4/", "model": "page-model", "api_key": "super-secret-key"}
    )
    body = client.get("/api/v1/ai/settings").json()
    assert body["has_key"] is True
    assert body["key_hint"] == "…-key"
    assert body["key_source"] == "page"
    assert "super-secret-key" not in json.dumps(body)


def test_saving_without_a_key_keeps_the_one_already_stored(client, store: Path) -> None:
    runtime_settings.write_store({"api_key": "stored-key"})
    body = client.put(
        "/api/v1/ai/settings",
        json={"enabled": True, "base_url": "https://page.example/v4/", "model": "new-model"},
    ).json()
    assert body["model"] == "new-model"
    assert body["has_key"] is True
    assert runtime_settings.read_store()["api_key"] == "stored-key"


def test_saving_an_empty_key_removes_it(client, store: Path) -> None:
    runtime_settings.write_store({"api_key": "stored-key"})
    body = client.put(
        "/api/v1/ai/settings",
        json={"enabled": True, "base_url": "https://page.example/v4/", "model": "m", "api_key": ""},
    ).json()
    assert body["has_key"] is False
    assert body["key_source"] == "none"
    assert body["configured"] is False
    assert runtime_settings.read_store()["api_key"] == ""


def test_the_test_endpoint_names_what_is_missing_without_calling_out(client, store: Path) -> None:
    body = client.post("/api/v1/ai/settings/test", json={"base_url": "", "model": "", "api_key": ""}).json()
    assert body["ok"] is False
    assert body["error_code"] == "ai_not_configured"
    assert body["latency_ms"] == 0
    for word in ("接口地址", "模型", "API Key"):
        assert word in body["error_message"]


def test_the_test_endpoint_omits_what_it_falls_back_to(client, store: Path) -> None:
    """A field the form leaves out is the stored one; a field it sends empty
    is empty. An empty model must not quietly test the stored model."""
    runtime_settings.write_store(
        {"enabled": True, "base_url": "https://page.example/v4/", "model": "stored-model", "api_key": "k"}
    )
    body = client.post("/api/v1/ai/settings/test", json={"model": ""}).json()
    assert body["ok"] is False
    assert body["error_code"] == "ai_not_configured"
    assert "模型" in body["error_message"]


class _FakeClient:
    """Stands in for the HTTP client, so the test endpoint is exercised
    without a network call."""

    instances: list["_FakeClient"] = []

    def __init__(self, **kwargs) -> None:
        self.kwargs = kwargs
        self.messages: list[list[dict]] = []
        self.closed = False
        _FakeClient.instances.append(self)

    def complete(self, messages, *, max_tokens=800, temperature=0.2):
        from app.ai.client import ChatResult

        self.messages.append(messages)
        return ChatResult(content="连通正常", usage={"total_tokens": 9})

    def close(self) -> None:
        self.closed = True


def test_the_test_endpoint_calls_the_model_and_brings_back_its_reply(client, store: Path, monkeypatch) -> None:
    from app.api.v1 import ai as ai_api

    _FakeClient.instances.clear()
    monkeypatch.setattr(ai_api, "ZhipuClient", _FakeClient)
    body = client.post(
        "/api/v1/ai/settings/test",
        json={"base_url": "https://page.example/v4/", "model": "m", "api_key": "k"},
    ).json()
    assert body["ok"] is True
    assert body["reply"] == "连通正常"
    assert body["model"] == "m"

    client_built = _FakeClient.instances[-1]
    assert client_built.kwargs["api_key"] == "k"
    assert client_built.kwargs["base_url"] == "https://page.example/v4/"
    assert client_built.kwargs["model"] == "m"
    assert client_built.kwargs["max_retries"] == 0, "a test is one call, not a retry loop"
    assert client_built.closed is True, "the client is closed, not left holding a socket"

    sent = client_built.messages[0]
    assert len(sent) == 1
    assert sent[0]["role"] == "user"
    assert "连通性测试" in sent[0]["content"]
    assert "心率" not in sent[0]["content"] and "睡眠" not in sent[0]["content"], "no health data is sent"
