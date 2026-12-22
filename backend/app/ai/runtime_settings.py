"""AI settings the reader can change from the page.

The backend has always read its AI configuration from `.env`. This adds a
second source the page can write: one small JSON file beside the database.
What is in that file wins over `.env`; deleting the file falls back to `.env`
again.

The API key is written to disk in plain text, the same as it is in `.env`,
and it is never sent back to the page. The page is told whether a key is set
and its last four characters, which is enough to tell two keys apart and not
enough to use one.

Nothing here touches the scoring rules, the weights, the factors or the
database schema: this is configuration for one outbound HTTP client.
"""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any

from pydantic import SecretStr

from app.core.config import PROJECT_ROOT, Settings

STORE_PATH = PROJECT_ROOT / "data" / "ai_settings.json"

#: what the page may write, and nothing else
FIELDS = ("enabled", "base_url", "model", "api_key")


def read_store() -> dict[str, Any]:
    """What the page has written, or nothing when it never has."""
    try:
        raw = STORE_PATH.read_text(encoding="utf-8")
    except (FileNotFoundError, NotADirectoryError):
        return {}
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return {}
    if not isinstance(data, dict):
        return {}
    return {key: data[key] for key in FIELDS if key in data}


def write_store(data: dict[str, Any]) -> None:
    """Write the store, so a crash mid-write cannot leave half a file."""
    STORE_PATH.parent.mkdir(parents=True, exist_ok=True)
    payload = {key: data[key] for key in FIELDS if key in data}
    handle = tempfile.NamedTemporaryFile(
        "w", encoding="utf-8", dir=STORE_PATH.parent, delete=False, suffix=".tmp"
    )
    try:
        json.dump(payload, handle, ensure_ascii=False, indent=2)
        handle.flush()
        os.fsync(handle.fileno())
    finally:
        handle.close()
    os.replace(handle.name, STORE_PATH)
    # the file holds a key: nobody but the owner should be able to read it
    os.chmod(STORE_PATH, 0o600)


def clear_store() -> None:
    """Forget what the page wrote, so `.env` is the source again."""
    try:
        STORE_PATH.unlink()
    except FileNotFoundError:
        pass


def apply_overrides(settings: Settings) -> Settings:
    """The settings as the page has them, over the ones from `.env`."""
    data = read_store()
    if not data:
        return settings
    updates: dict[str, Any] = {}
    if isinstance(data.get("enabled"), bool):
        updates["ai_enabled"] = data["enabled"]
    base_url = data.get("base_url")
    if isinstance(base_url, str) and base_url.strip():
        updates["zhipu_base_url"] = base_url.strip()
    model = data.get("model")
    if isinstance(model, str) and model.strip():
        updates["zhipu_model"] = model.strip()
    if isinstance(data.get("api_key"), str):
        key = data["api_key"].strip()
        updates["zhipu_api_key"] = SecretStr(key) if key else None
    return settings.model_copy(update=updates) if updates else settings


def key_hint(key: str | None) -> str | None:
    """Enough of a key to tell two apart, never enough to use one."""
    if not key:
        return None
    tail = key[-4:]
    return f"…{tail}" if len(key) > 4 else "…"


def key_source(settings: Settings) -> str:
    """Where the key in force comes from: the page, or `.env`."""
    stored = read_store().get("api_key")
    if isinstance(stored, str):
        return "page" if stored.strip() else "none"
    return "env" if settings.zhipu_api_key_value else "none"
