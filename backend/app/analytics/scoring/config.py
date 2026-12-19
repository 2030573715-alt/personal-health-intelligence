"""Load the versioned V3.0 scoring rule configuration."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

RULES_PATH = Path(__file__).with_name("rules_v3_0.json")


@lru_cache(maxsize=1)
def load_rules() -> dict:
    return json.loads(RULES_PATH.read_text(encoding="utf-8"))


def rules_path() -> str:
    return "backend/app/analytics/scoring/rules_v3_0.json"


def rating_for(score: float | None) -> str | None:
    """Convert a 0-10 score to the rounded, gap-free five-grade label."""
    if score is None:
        return None
    value = float(score)
    for band in load_rules()["rating_bounds"]:
        if "max_inclusive" in band:
            if band["min"] <= value <= band["max_inclusive"]:
                return band["label"]
        elif band["min"] <= value < band["max_exclusive"]:
            return band["label"]
    return None


def all_factors() -> list[dict]:
    return [f for d in load_rules()["dimensions"] for f in d["factors"]]


def factor_by_key(key: str) -> dict | None:
    for f in all_factors():
        if f["key"] == key:
            return f
    return None
