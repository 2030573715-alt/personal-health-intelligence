from __future__ import annotations

import json
from pathlib import Path

RULES_PATH = Path(__file__).resolve().parents[1] / "app" / "analytics" / "scoring" / "rules_v3_0.json"


def load_rules():
    return json.loads(RULES_PATH.read_text(encoding="utf-8"))


def test_dimension_weights_sum_to_one_and_rating_bounds_are_continuous():
    rules = load_rules()
    assert sum(d["weight"] for d in rules["dimensions"]) == 1.0
    assert [d["key"] for d in rules["dimensions"]] == ["recovery", "exercise", "behavior", "stress"]
    bounds = rules["rating_bounds"]
    assert bounds[0]["min"] == 0 and bounds[-1]["max_inclusive"] == 10
    for left, right in zip(bounds, bounds[1:]):
        assert left["max_exclusive"] == right["min"]
    assert [b["label"] for b in bounds] == ["明显异常", "不太理想", "一般", "比较健康", "状态很好"]


def test_all_factors_have_required_fields_and_unique_keys():
    rules = load_rules()
    keys = []
    allowed_methods = {"clinical_anchor", "personal_baseline", "inferred_composite", "display_only"}
    for dim in rules["dimensions"]:
        assert dim["factors"], dim["key"]
        for factor in dim["factors"]:
            keys.append(factor["key"])
            assert factor["name"] and isinstance(factor["weight"], (int, float))
            assert factor["unit"] and factor["direction"] and factor["basis"] and factor["explanation"]
            assert factor["method"] in allowed_methods
            assert factor["minimum_valid_days"] >= 1
            if factor["method"] == "clinical_anchor":
                assert {"zero", "full"} <= set(factor["anchors"])
                assert factor["anchors"]["full"] > factor["anchors"]["zero"]
            if factor["method"] == "personal_baseline":
                assert factor["anchors"] and factor["metric"] or factor["key"] == "sleep_regularity"
            if factor["method"] == "inferred_composite":
                assert factor["sources"] and len(factor["sources"]) >= 2
                assert all(s in keys for s in factor["sources"])
            if factor["method"] == "display_only":
                assert "score" not in factor  # no hard-coded score in config
    assert len(keys) == len(set(keys))


def test_only_supported_methods_can_score_and_display_only_has_zero_effective_share():
    rules = load_rules()
    factors = [f for d in rules["dimensions"] for f in d["factors"]]
    display = [f for f in factors if f["method"] == "display_only"]
    assert {f["key"] for f in display} >= {"oxygen_saturation", "vo2max", "heart_rate", "sleep_structure"}
    assert all(f["weight"] >= 0 for f in factors)
    assert next(f for f in factors if f["key"] == "vo2max")["weight"] == 0
    # Only explicitly documented methods are present; no invented clinical thresholds
    clinical = [f for f in factors if f["method"] == "clinical_anchor"]
    assert {f["key"] for f in clinical} == {"sleep_total"}


def test_data_dictionary_documents_every_factor_key():
    rules = load_rules()
    doc = (RULES_PATH.parents[3].parent / "docs" / "v3" / "FACTOR_DATA_DICTIONARY.md").read_text(encoding="utf-8")
    for dim in rules["dimensions"]:
        for factor in dim["factors"]:
            assert factor["key"] in doc, factor["key"]
