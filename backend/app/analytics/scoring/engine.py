"""Deterministic V3.0 four-dimension scoring engine.

All outputs are computed from daily_metrics + the raw sleep segments needed for
the derived sleep-regularity factor. The engine never calls AI and never
treats a missing factor as a zero score.
"""
from __future__ import annotations

import math
import statistics
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.analytics.metrics import METRICS, is_plausible
from app.analytics.scoring.config import load_rules, rating_for, rules_path
from app.models.daily_metric import DailyMetric
from app.models.health_sample import HealthSample
from app.models.v3_assessment import (
    AssessmentRun,
    DimensionAssessment,
    FactorAssessment,
    ScoringRuleVersion,
)

SLEEP_TYPE = "HKCategoryTypeIdentifierSleepAnalysis"
SLEEP_ASLEEP = {
    "HKCategoryValueSleepAnalysisAsleepCore",
    "HKCategoryValueSleepAnalysisAsleepDeep",
    "HKCategoryValueSleepAnalysisAsleepREM",
    "HKCategoryValueSleepAnalysisAsleepUnspecified",
}


def _utc_naive(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value
    return value.astimezone(timezone.utc).replace(tzinfo=None)


def _source_group(source_name: str | None, device_name: str | None) -> int:
    source = (source_name or "").lower()
    device = (device_name or "").lower()
    if "iwatch" in source or "watch" in source or "apple watch" in device:
        return 2
    if "iphone" in source or "iphone" in device:
        return 1
    return 0


def _percentile(ordered: list[float], fraction: float) -> float | None:
    if not ordered:
        return None
    if len(ordered) == 1:
        return float(ordered[0])
    pos = (len(ordered) - 1) * fraction
    lo = int(pos)
    hi = min(lo + 1, len(ordered) - 1)
    weight = pos - lo
    return float(ordered[lo] * (1 - weight) + ordered[hi] * weight)


def _clamp(value: float, low: float = 0.0, high: float = 10.0) -> float:
    return max(low, min(high, value))


def _window_stats(rows: dict[str, list[DailyMetric]], metric: str, start: date, end: date) -> dict[str, Any]:
    definition = METRICS[metric]
    all_rows = [row for row in rows.get(metric, []) if start <= row.local_date <= end]
    values: list[tuple[date, float]] = []
    for row in all_rows:
        value = getattr(row, definition.value_field)
        if value is None or row.sample_count <= 0 or not is_plausible(definition, float(value)):
            continue
        values.append((row.local_date, float(value)))
    numbers = sorted(v for _day, v in values)
    return {
        "values": values,
        "valid_days": len(values),
        "calendar_days": (end - start).days + 1,
        "expected_days": (end - start).days + 1,
        "sample_count": sum(int(row.sample_count) for row in all_rows if getattr(row, definition.value_field) is not None),
        "raw_rows": len(all_rows),
        "median": float(statistics.median(numbers)) if numbers else None,
        "q1": _percentile(numbers, 0.25),
        "q3": _percentile(numbers, 0.75),
        "min": min(numbers) if numbers else None,
        "max": max(numbers) if numbers else None,
    }


def _baseline_stats(
    rows: dict[str, list[DailyMetric]],
    metric: str,
    current_start: date,
    minimum_valid_days: int,
    fallback_days: int,
) -> dict[str, Any]:
    """Personal baseline immediately before the current window.

    Tries 90 days; if fewer than the minimum valid days, uses the preceding
    180 days instead (and marks fallback_used).
    """
    end = current_start - timedelta(days=1)
    primary = None
    chosen = None
    for window_days in (90, fallback_days):
        start = end - timedelta(days=window_days - 1)
        stats = _window_stats(rows, metric, start, end)
        stats["window_start"] = start
        stats["window_end"] = end
        stats["window_days"] = window_days
        if primary is None:
            primary = stats
        if stats["valid_days"] >= minimum_valid_days:
            chosen = stats
            break
    stats = chosen or primary or {"values": [], "valid_days": 0, "window_days": 90, "window_start": end, "window_end": end}
    chosen = stats
    values = sorted(v for _d, v in chosen.get("values", []))
    center = chosen.get("median") or (float(statistics.median(values)) if values else None)
    q1 = chosen.get("q1")
    q3 = chosen.get("q3")
    if q1 is None or q3 is None:
        q1 = _percentile(values, 0.25)
        q3 = _percentile(values, 0.75)
    iqr = (q3 - q1) if q1 is not None and q3 is not None else 0.0
    if center is not None and values:
        mad = float(statistics.median([abs(v - center) for v in values]))
    else:
        mad = 0.0
    scale = None
    if values:
        scale = max(iqr / 1.349, mad * 1.4826, 0.0)
    return {
        "window_start": chosen.get("window_start").isoformat() if chosen.get("window_start") else None,
        "window_end": chosen.get("window_end").isoformat() if chosen.get("window_end") else None,
        "window_days": chosen.get("window_days", 90),
        "valid_days": chosen.get("valid_days", 0),
        "expected_days": chosen.get("window_days", 90),
        "center": round(center, 6) if center is not None else None,
        "scale": round(scale, 6) if scale is not None else None,
        "iqr": round(iqr, 6),
        "mad": round(mad, 6),
        "sufficient": center is not None and chosen.get("valid_days", 0) >= minimum_valid_days,
        "fallback_used": chosen.get("window_days") == fallback_days and chosen.get("window_days") != 90,
        "raw_center_median": round(center, 6) if center is not None else None,
        "raw_scale": scale,
    }


def _sleep_schedule(session: Session) -> dict[date, dict[str, Any]]:
    """Identify a main sleep cluster per night for the derived regularity factor.

    Clusters Asleep* segments by <=180-minute gaps and chooses the longest
    cluster. Returns night date -> onset/wake minutes relative to 18:00.
    """
    rows = session.execute(
        select(
            HealthSample.start_time_utc,
            HealthSample.end_time_utc,
            HealthSample.value_text,
            HealthSample.source_name,
            HealthSample.device_name,
            HealthSample.original_tz_offset_minutes,
        ).where(HealthSample.sample_type == SLEEP_TYPE, HealthSample.value_text.in_(SLEEP_ASLEEP))
    ).all()
    nights: dict[date, dict[int, list[tuple[datetime, datetime]]]] = defaultdict(lambda: defaultdict(list))
    for start, end, value, source, device, offset in rows:
        if value not in SLEEP_ASLEEP:
            continue
        start_utc, end_utc = _utc_naive(start), _utc_naive(end)
        if (end_utc - start_utc).total_seconds() <= 0:
            continue
        minutes = int(offset) if offset is not None else 480
        local_start = start_utc + timedelta(minutes=minutes)
        local_end = end_utc + timedelta(minutes=minutes)
        nights[local_end.date()][_source_group(source, device)].append((local_start, local_end))

    result: dict[date, dict[str, Any]] = {}
    for night, groups in nights.items():
        chosen_group = next((g for g in (2, 1, 0) if groups.get(g)), None)
        if chosen_group is None:
            continue
        segments = sorted(groups[chosen_group])
        if not segments:
            continue
        clusters: list[list[tuple[datetime, datetime]]] = [[segments[0]]]
        for segment in segments[1:]:
            if (segment[0] - clusters[-1][-1][1]).total_seconds() <= 180 * 60:
                clusters[-1].append(segment)
            else:
                clusters.append([segment])
        main = max(clusters, key=lambda cluster: sum((b[1] - b[0]).total_seconds() for b in cluster))
        total_hours = sum((b[1] - b[0]).total_seconds() for b in main) / 3600
        if total_hours < 3:
            continue
        onset = min(b[0] for b in main)
        wake = max(b[1] for b in main)
        onset_minutes = ((onset.hour * 60 + onset.minute) - 18 * 60) % 1440
        wake_minutes = ((wake.hour * 60 + wake.minute) - 18 * 60) % 1440
        result[night] = {
            "onset_minutes": float(onset_minutes),
            "wake_minutes": float(wake_minutes),
            "duration_minutes": round(total_hours * 60, 1),
            "group": chosen_group,
            "segments": len(main),
        }
    return result


def _sleep_regularity_stats(schedule: dict[date, dict[str, Any]], start: date, end: date) -> dict[str, Any]:
    selected = [(day, v) for day, v in schedule.items() if start <= day <= end]
    onsets = sorted(v["onset_minutes"] for _day, v in selected)
    wakes = sorted(v["wake_minutes"] for _day, v in selected)
    return {
        "nights": len(selected),
        "calendar_days": (end - start).days + 1,
        "onset_median": float(statistics.median(onsets)) if onsets else None,
        "wake_median": float(statistics.median(wakes)) if wakes else None,
        "selected": selected,
    }


def _sleep_regularity_current(
    schedule: dict[date, dict[str, Any]], current_start: date, latest: date, minimum_valid_days: int, fallback_days: int
) -> dict[str, Any]:
    """Return current/base stats for the derived regularity factor."""
    current_schedule = _sleep_regularity_stats(schedule, current_start, latest)
    base_end = current_start - timedelta(days=1)
    primary = None
    chosen = None
    for window_days in (90, fallback_days):
        start = base_end - timedelta(days=window_days - 1)
        stats = _sleep_regularity_stats(schedule, start, latest if False else base_end)
        stats["window_start"], stats["window_end"], stats["window_days"] = start, base_end, window_days
        if primary is None:
            primary = stats
        if stats["nights"] >= minimum_valid_days:
            chosen = stats
            break
    base = chosen or primary
    if not base or base["nights"] < 1 or base["onset_median"] is None:
        return {"valid_days": current_schedule["nights"], "expected_days": current_schedule["calendar_days"],
                "median": None, "baseline": None, "fallback_used": False}
    devs = [abs(v["onset_minutes"] - base["onset_median"]) + abs(v["wake_minutes"] - base["wake_median"])
            for _day, v in base["selected"]]
    devs = [d / 2 for d in devs]
    devs_sorted = sorted(devs)
    center = float(statistics.median(devs))
    q1, q3 = _percentile(devs_sorted, 0.25), _percentile(devs_sorted, 0.75)
    iqr = (q3 - q1) if q1 is not None and q3 is not None else 0.0
    mad = float(statistics.median([abs(d - center) for d in devs]))
    scale = max(iqr / 1.349, mad * 1.4826, 0.0)
    current_devs = [
        (abs(v["onset_minutes"] - base["onset_median"]) + abs(v["wake_minutes"] - base["wake_median"])) / 2
        for _day, v in current_schedule["selected"]
    ]
    return {
        "valid_days": current_schedule["nights"],
        "expected_days": current_schedule["calendar_days"],
        "median": float(statistics.median(current_devs)) if current_devs else None,
        "baseline": {
            "window_start": base["window_start"].isoformat() if base.get("window_start") else None,
            "window_end": base["window_end"].isoformat() if base.get("window_end") else None,
            "window_days": base["window_days"],
            "valid_days": base["nights"],
            "center": round(center, 6),
            "scale": round(scale, 6),
            "iqr": round(iqr, 6),
            "mad": round(mad, 6),
            "sufficient": base["nights"] >= minimum_valid_days,
            "fallback_used": base["window_days"] != 90,
            "onset_median_minutes": round(base["onset_median"], 3),
            "wake_median_minutes": round(base["wake_median"], 3),
        },
        "fallback_used": base["window_days"] != 90,
    }


def _personal_anchor_score(factor: dict, value: float, baseline: dict) -> tuple[float, dict]:
    center, scale = baseline.get("center"), baseline.get("scale")
    if center is None or scale is None or scale <= 0:
        raise ValueError("baseline unavailable")
    direction = factor["direction"]
    anchors = factor.get("anchors", {})
    if direction == "two_sided":
        full_z = float(anchors.get("full_band_z", 0.5))
        zero_z = float(anchors.get("zero_band_z", 2.0))
        z = abs((value - center) / scale)
        if z <= full_z:
            score = 10.0
        elif z >= zero_z:
            score = 0.0
        else:
            score = 10.0 * (zero_z - z) / (zero_z - full_z)
        anchor = {
            "method": "personal_baseline",
            "full_low": round(center - full_z * scale, 4),
            "full_high": round(center + full_z * scale, 4),
            "zero_low": round(center - zero_z * scale, 4),
            "zero_high": round(center + zero_z * scale, 4),
            "center": round(center, 4), "scale": round(scale, 4),
            "full_band_z": full_z, "zero_band_z": zero_z,
        }
    else:
        full_z = float(anchors.get("full_z", 1.0))
        zero_z = float(anchors.get("zero_z", -1.5 if direction == "higher_is_better" else 1.5))
        if direction == "higher_is_better":
            full = center + full_z * scale
            zero = center + zero_z * scale
            score = (value - zero) / (full - zero) * 10.0
        elif direction == "lower_is_better":
            full = center - full_z * scale
            zero = center + zero_z * scale
            score = (zero - value) / (zero - full) * 10.0
        else:
            raise ValueError(f"unsupported personal direction: {direction}")
        anchor = {"method": "personal_baseline", "zero": round(zero, 4), "full": round(full, 4),
                  "center": round(center, 4), "scale": round(scale, 4)}
    return round(_clamp(score), 2), anchor


def _base_factor_record(factor: dict, dimension_key: str, rule_version: str) -> dict:
    return {
        "dimension_key": dimension_key,
        "factor_key": factor["key"],
        "score": None,
        "rating": None,
        "current_value": None,
        "unit": factor.get("unit"),
        "baseline_json": {},
        "anchors_json": {},
        "coverage_json": {"valid_days": 0, "expected_days": 0, "ratio": 0.0},
        "included_in_dimension": False,
        "exclusion_reason": None,
        "explanation_code": None,
        "rule_version": rule_version,
        "explanation_json": {},
    }


def _coverage(stats: dict[str, Any]) -> dict[str, Any]:
    expected = int(stats.get("expected_days", stats.get("calendar_days", 0)) or 0)
    valid = int(stats.get("valid_days", 0))
    return {"valid_days": valid, "expected_days": expected,
            "ratio": round(valid / expected, 4) if expected else 0.0}


def _finite(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _metric_factor(
    factor: dict,
    dimension_key: str,
    daily: dict[str, list[DailyMetric]],
    current_start: date,
    latest: date,
    rule_version: str,
    rules: dict,
) -> dict:
    record = _base_factor_record(factor, dimension_key, rule_version)
    metric = factor.get("metric")
    minimum = int(factor.get("minimum_valid_days", 21))
    if metric is None:
        record["exclusion_reason"] = factor.get("reason_code", "display_only")
        record["explanation_code"] = "display_only"
        record["explanation_json"] = {"summary": factor.get("explanation", ""), "basis": factor.get("basis", "")}
        return record
    current_stats = _window_stats(daily, metric, current_start, latest)
    current_value = current_stats["median"]
    baseline = _baseline_stats(daily, metric, current_start, minimum, int(rules["baseline_fallback_window_days"]))
    # baseline scale floor is factor specific
    if baseline.get("scale") is not None:
        baseline["scale"] = max(baseline["scale"], float(factor.get("min_scale", 0.0)))
    record["current_value"] = round(current_value, 6) if current_value is not None else None
    record["baseline_json"] = {k: v for k, v in baseline.items() if k not in {"raw_center_median", "raw_scale"}}
    record["coverage_json"] = _coverage(current_stats)
    record["anchors_json"] = {"method": factor["method"], "direction": factor["direction"]}
    record["explanation_json"] = {
        "summary": factor.get("explanation", ""),
        "basis": factor.get("basis", ""),
    }
    if factor["method"] == "display_only":
        record["exclusion_reason"] = factor.get("reason_code", "display_only")
        record["explanation_code"] = "display_only"
        record["explanation_json"]["summary"] = (
            f"{factor['name']}当前 {record['current_value']} {factor.get('unit') or ''}；仅展示，不参与维度评分。"
            if record["current_value"] is not None else factor.get("explanation", "")
        )
        return record

    if current_value is None or current_stats["valid_days"] == 0:
        record["exclusion_reason"] = "no_valid_data"
        record["explanation_code"] = "no_valid_data"
        return record
    if current_stats["valid_days"] < minimum:
        record["exclusion_reason"] = "insufficient_current_data"
        record["explanation_code"] = "insufficient_current_data"
        record["explanation_json"]["summary"] = f"{factor['name']}当前有效数据 {current_stats['valid_days']}/{minimum} 天，数据不足，不参与评分。"
        return record
    if factor.get("minimum_positive_days") is not None:
        positive = sum(1 for _day, value in current_stats["values"] if value > 0)
        if positive < int(factor["minimum_positive_days"]):
            record["exclusion_reason"] = "positive_days_below_minimum"
            record["explanation_code"] = "positive_days_below_minimum"
            _fill_explanation(record, factor, baseline, f"有效运动日仅 {positive}/{factor['minimum_positive_days']} 天，数据不足，不参与评分。")
            return record
    if factor.get("minimum_valid_weeks") is not None:
        weeks = {(d.isocalendar().year, d.isocalendar().week) for d, _value in current_stats["values"]}
        if len(weeks) < int(factor["minimum_valid_weeks"]):
            record["exclusion_reason"] = "valid_weeks_below_minimum"
            record["explanation_code"] = "valid_weeks_below_minimum"
            _fill_explanation(record, factor, baseline, f"有效周数 {len(weeks)}/{factor['minimum_valid_weeks']} 周，运动频率数据不足，不参与评分。")
            return record

    if factor["method"] == "clinical_anchor":
        args = factor["anchors"]
        zero, full = float(args["zero"]), float(args["full"])
        raw = (current_value - zero) / (full - zero) * 10.0
        score = round(_clamp(raw), 2)
        record["anchors_json"] = {"method": "clinical_anchor", "zero": zero, "full": full,
                                  "direction": "toward_target"}
        record["included_in_dimension"] = True
        record["explanation_code"] = "clinical_anchor_linear"
    elif factor["method"] == "personal_baseline" and factor.get("value_source") == "sleep_schedule_irregularity":
        # This path is implemented by _sleep_regularity_factor (never reached here).
        raise AssertionError("sleep regularity has its own value source")
    elif factor["method"] == "personal_baseline":
        if not baseline.get("sufficient"):
            record["exclusion_reason"] = "insufficient_baseline_data"
            record["explanation_code"] = "insufficient_baseline_data"
            record["explanation_json"]["summary"] = (
                f"{factor['name']}个人基线有效天 {baseline['valid_days']}/{minimum} 天，不足，不评分，不使用 0 分替代。"
            )
            return record
        score, anchor = _personal_anchor_score(factor, current_value, baseline)
        record["anchors_json"] = anchor
        record["included_in_dimension"] = True
        record["explanation_code"] = "personal_baseline_anchor"
    else:
        record["exclusion_reason"] = "unsupported_method"
        record["explanation_code"] = "unsupported_method"
        return record

    record["score"] = score
    record["rating"] = rating_for(score) if score is not None else None
    _fill_comparison(record, factor, current_value, baseline)
    _fill_explanation(record, factor, baseline, None)
    return record


def _fill_comparison(record: dict, factor: dict, current_value: float, baseline: dict) -> None:
    center = baseline.get("center")
    if center is None:
        record["explanation_json"]["comparison"] = None
        return
    delta = current_value - center
    record["explanation_json"]["comparison"] = {
        "delta": round(delta, 4),
        "delta_percent": round(delta / abs(center) * 100, 2) if center else None,
        "direction": "above_baseline" if delta > 0 else "below_baseline" if delta < 0 else "at_baseline",
        "baseline_center": center,
    }


def _fill_explanation(record: dict, factor: dict, baseline: dict, override: str | None) -> None:
    if override:
        record["explanation_json"]["summary"] = override
        return
    score = record.get("score")
    rating = record.get("rating")
    current = record.get("current_value")
    unit = factor.get("unit") or ""
    baseline_center = baseline.get("center")
    text = (
        f"{factor.get('explanation', '')} 当前中位数 {current:.4g} {unit}；"
        f"个人基线中心 {baseline_center:.4g} {unit}；得分 {score:.2f}/10（{rating}）。"
        if current is not None and baseline_center is not None and score is not None
        else f"{factor.get('explanation', '')} 得分 {score}/10。"
    )
    record["explanation_json"]["summary"] = text
    record["explanation_json"]["baseline"] = {k: v for k, v in baseline.items() if k in
                                                {"center", "scale", "window_days", "valid_days"}}


def _sleep_regularity_factor(factor: dict, dimension_key: str, schedule: dict, current_start: date,
                             latest: date, rule_version: str, rules: dict) -> dict:
    record = _base_factor_record(factor, dimension_key, rule_version)
    minimum = int(factor.get("minimum_valid_days", 21))
    result = _sleep_regularity_current(schedule, current_start, latest, minimum, int(rules["baseline_fallback_window_days"]))
    baseline = result.get("baseline") or {}
    if baseline.get("scale") is not None:
        baseline["scale"] = max(baseline["scale"], float(factor.get("min_scale", 0.0)))
    record["current_value"] = round(result["median"], 4) if result.get("median") is not None else None
    record["baseline_json"] = baseline
    record["coverage_json"] = _coverage(result)
    record["explanation_json"] = {"summary": factor.get("explanation", ""), "basis": factor.get("basis", "")}
    record["anchors_json"] = {"method": "personal_baseline", "direction": factor["direction"]}
    if result["median"] is None or result["valid_days"] == 0:
        record["exclusion_reason"] = "no_valid_data"
        record["explanation_code"] = "no_valid_data"
        return record
    if result["valid_days"] < minimum:
        record["exclusion_reason"] = "insufficient_current_data"
        record["explanation_code"] = "insufficient_current_data"
        record["explanation_json"]["summary"] = f"作息规律性当前有效夜 {result['valid_days']}/{minimum}，数据不足，不评分。"
        return record
    if not baseline.get("sufficient"):
        record["exclusion_reason"] = "insufficient_baseline_data"
        record["explanation_code"] = "insufficient_baseline_data"
        record["explanation_json"]["summary"] = f"作息规律性基线有效夜 {baseline.get('valid_days', 0)}/{minimum}，数据不足，不评分。"
        return record
    score, anchor = _personal_anchor_score(factor, result["median"], baseline)
    record["score"] = score
    record["rating"] = rating_for(score)
    record["anchors_json"] = anchor
    record["included_in_dimension"] = True
    record["explanation_code"] = "personal_baseline_anchor"
    _fill_comparison(record, factor, result["median"], baseline)
    _fill_explanation(record, factor, baseline, None)
    record["explanation_json"]["sleep_schedule"] = {
        "onset_median_minutes": baseline.get("onset_median_minutes"),
        "wake_median_minutes": baseline.get("wake_median_minutes"),
        "rule": "main sleep cluster (gap <= 180 min, longest cluster >=3h), Watch preferred",
    }
    return record


def _composite_factor(factor: dict, dimension_key: str, records_by_key: dict[str, dict], rule_version: str) -> dict:
    record = _base_factor_record(factor, dimension_key, rule_version)
    sources = factor.get("sources", [])
    source_records = [records_by_key[s] for s in sources if s in records_by_key]
    source_scores = [item.get("score") for item in source_records]
    valid = len(source_records) == len(sources) and all(score is not None for score in source_scores)
    record["anchors_json"] = {"method": "inferred_composite", "source_factors": sources}
    record["baseline_json"] = {"method": "inferred_composite", "source_factors": sources}
    record["coverage_json"] = {"valid_days": 0, "expected_days": 30, "ratio": 0.0,
                               "aggregation": "min_of_source_factor_coverage"}
    record["explanation_json"] = {"summary": factor.get("explanation", ""), "basis": factor.get("basis", "")}
    if not valid:
        record["exclusion_reason"] = "source_factor_unavailable"
        record["explanation_code"] = "source_factor_unavailable"
        record["explanation_json"]["summary"] = (
            f"{factor['name']}需要 {'、'.join(sources)} 两个源因子同时有效；当前数据不足，未生成辅助指数。"
        )
        return record
    score = round(sum(float(s) for s in source_scores) / len(source_scores), 2)
    record["score"] = score
    record["rating"] = rating_for(score)
    record["current_value"] = score
    record["included_in_dimension"] = True
    record["explanation_code"] = "inferred_composite_mean"
    coverages = [item.get("coverage_json", {}) for item in source_records]
    ratio = min(float(c.get("ratio", 0.0)) for c in coverages)
    valid_days = min(int(c.get("valid_days", 0)) for c in coverages)
    expected = max(int(c.get("expected_days", 0)) for c in coverages) or 30
    record["coverage_json"] = {"valid_days": valid_days, "expected_days": expected, "ratio": round(ratio, 4),
                               "aggregation": "min_of_source_factor_coverage"}
    names = []
    for source in sources:
        rec = records_by_key[source]
        names.append(f"{source}={rec.get('score')}")
    record["explanation_json"]["summary"] = (
        f"{factor.get('explanation', '')} 源因子：{'，'.join(names)}；组合分 {score:.2f}/10（{record['rating']}）。"
        "该组合分数是复用其他维度信号的辅助观察，不是直接心理测量，不能判定焦虑、抑郁或其他心理疾病。"
    )
    record["explanation_json"]["source_scores"] = dict(zip(sources, source_scores))
    return record


def _build_dimension(dim: dict, records: list[dict], factor_map: dict[str, dict], rule_version: str) -> dict:
    factors = dim["factors"]
    records_for_dim = [records_by_key_item for records_by_key_item in records if records_by_key_item["dimension_key"] == dim["key"]]
    by_key = {rec["factor_key"]: rec for rec in records_for_dim}
    valid = [rec for rec in records_for_dim if rec.get("included_in_dimension") and rec.get("score") is not None]
    weights = {f["key"]: float(f.get("weight", 0)) for f in factors}
    total_weight = sum(weights.values())
    valid_weight = sum(weights.get(rec["factor_key"], 0.0) for rec in valid)
    valid_count = len(valid)
    scoreable = [f for f in factors if f.get("method") != "display_only"]
    missing_count = len([f for f in scoreable if f["key"] not in {r["factor_key"] for r in valid}])
    min_valid = int(dim.get("minimum_valid_factors", 1))
    if valid_count < min_valid or valid_weight <= 0:
        score = None
    else:
        score = round(10.0 * sum(rec["score"] * weights.get(rec["factor_key"], 0.0) for rec in valid) / valid_weight, 2)
    rating = rating_for(score / 10.0) if score is not None else None
    factor_weight_coverage = round(valid_weight / total_weight, 4) if total_weight else 0.0
    data_coverage = (round(sum(float(rec.get("coverage_json", {}).get("ratio", 0.0)) * weights.get(rec["factor_key"], 0.0)
                              for rec in valid) / valid_weight, 4) if valid_weight else 0.0)
    if score is None:
        status = "insufficient_data"
    elif missing_count > 0:
        status = "partial"
    else:
        status = "sufficient"
    missing = []
    for factor in factors:
        rec = by_key.get(factor["key"])
        if rec and rec.get("score") is None:
            missing.append({"factor_key": factor["key"], "name": factor["name"],
                            "exclusion_reason": rec.get("exclusion_reason")})
    if score is None:
        summary = f"{dim['label']}：数据不足，暂不形成维度分数。"
        if valid_count < min_valid:
            summary += f" 需要至少 {min_valid} 个有效因子/信号，当前 {valid_count} 个。"
    elif status == "partial":
        summary = f"{dim['label']}得分 {score:.1f}/100（{rating}）；{valid_count} 个评分因子有效性有限，{missing_count} 个评分因子未纳入。"
    else:
        summary = f"{dim['label']}得分 {score:.1f}/100（{rating}），{valid_count} 个有效因子参与计算。"
    caveats = list(load_rules().get("caveats", []))
    if dim["key"] == "stress":
        caveats.append("本维度为压力相关生理/行为信号的辅助推断，不是直接心理测量；不能判定焦虑、抑郁或其他心理疾病；复用恢复/行为信号，未包含主观打卡。")
    if any(rec.get("exclusion_reason") == "display_only" for rec in records_for_dim):
        summary += " 部分因子仅展示，不参与评分。"
    explanation = {
        "summary": summary,
        "label": dim["label"],
        "dimension_weight": dim["weight"],
        "valid_weight": round(valid_weight, 4),
        "planned_weight": round(total_weight, 4),
        "valid_factor_count": valid_count,
        "missing_factor_count": missing_count,
        "missing_factors": missing,
        "factor_weight_coverage_note": "有效参与因子权重 / 该维度全部初始配置权重（含展示项）",
        "data_coverage_note": "有效参与因子覆盖率按有效权重加权平均",
        "caveats": caveats,
    }
    return {"dimension_key": dim["key"], "score": score, "rating": rating, "status": status,
            "dimension_weight": float(dim["weight"]), "factor_weight_coverage": factor_weight_coverage,
            "data_coverage": data_coverage, "valid_factor_count": valid_count,
            "missing_factor_count": missing_count, "explanation_json": explanation}


def _overall_from_dimensions(dimension_records: list[dict]) -> dict[str, Any]:
    valid_dims = [d for d in dimension_records if d["score"] is not None]
    valid_weight = sum(d["dimension_weight"] for d in valid_dims)
    valid_count = len(valid_dims)
    overall_score = None
    if valid_count >= 2 and valid_weight >= 0.60 - 1e-9:
        overall_score = round(sum(d["score"] * d["dimension_weight"] for d in valid_dims) / valid_weight, 2)
    overall_rating = rating_for(overall_score / 10.0) if overall_score is not None else None
    if overall_score is None:
        overall_status = "insufficient_data"
    elif valid_count < 4:
        overall_status = "partial"
    else:
        overall_status = "sufficient"
    data_coverage = (round(sum(d["data_coverage"] * d["dimension_weight"] for d in valid_dims) / valid_weight, 4)
                     if valid_weight else None)
    missing_dims = [d["dimension_key"] for d in dimension_records if d["score"] is None]
    return {
        "valid_dims": valid_dims,
        "valid_dimension_count": valid_count,
        "valid_dimension_weight": round(valid_weight, 4),
        "overall_score": overall_score,
        "overall_rating": overall_rating,
        "overall_status": overall_status,
        "data_coverage": data_coverage,
        "missing_dimensions": missing_dims,
    }


def rebuild_scoring(session: Session) -> dict[str, Any] | None:
    """Replace the current-version V3 scoring snapshot in one transaction.

    Returns None if the database has no daily_metrics. Old rule-version runs
    are kept; only rows for the current algorithm+rule version are replaced.
    """
    rules = load_rules()
    rule_version = rules["rule_version"]
    algorithm_version = rules["algorithm_version"]
    daily_rows = list(session.execute(select(DailyMetric).order_by(DailyMetric.local_date)).scalars())
    if not daily_rows:
        return None
    latest = max(row.local_date for row in daily_rows)
    current_start = latest - timedelta(days=int(rules["current_window_days"]) - 1)
    daily: dict[str, list[DailyMetric]] = defaultdict(list)
    for row in daily_rows:
        daily[row.metric].append(row)

    schedule = _sleep_schedule(session)
    factor_records: list[dict] = []
    records_by_key: dict[str, dict] = {}
    for dim in rules["dimensions"]:
        for factor in dim["factors"]:
            method = factor.get("method")
            if method == "inferred_composite":
                continue
            if factor.get("value_source") == "sleep_schedule_irregularity":
                rec = _sleep_regularity_factor(factor, dim["key"], schedule, current_start, latest, rule_version, rules)
            else:
                rec = _metric_factor(factor, dim["key"], daily, current_start, latest, rule_version, rules)
            factor_records.append(rec)
            records_by_key[factor["key"]] = rec
        if dim["key"] == "stress":
            for factor in dim["factors"]:
                if factor.get("method") == "inferred_composite":
                    rec = _composite_factor(factor, dim["key"], records_by_key, rule_version)
                    factor_records.append(rec)
                    records_by_key[factor["key"]] = rec

    dimension_records = [_build_dimension(dim, factor_records, records_by_key, rule_version)
                         for dim in rules["dimensions"]]
    overall = _overall_from_dimensions(dimension_records)
    valid_dims = overall["valid_dims"]
    valid_weight = overall["valid_dimension_weight"]
    valid_count = overall["valid_dimension_count"]
    overall_score = overall["overall_score"]
    overall_rating = overall["overall_rating"]
    overall_status = overall["overall_status"]
    data_coverage = overall["data_coverage"]
    missing_dims = overall["missing_dimensions"]
    summary = {
        "headline_base": (f"当前整体状态为「{overall_rating}」（{overall_score:.1f} 分）。" if overall_score is not None
                          else "当前数据不足，暂时无法给出完整评估。"),
        "valid_dimension_count": valid_count,
        "valid_dimension_weight": round(valid_weight, 4),
        "missing_dimensions": missing_dims,
        "overall_status": overall_status,
        "data_coverage": data_coverage,
        "caveats": list(rules.get("caveats", [])),
        "transition_note": "评分由后端确定性规则生成；AI 不参与计算。",
    }
    if overall_status == "partial":
        summary["headline_base"] += f" 当前为部分维度评估（{valid_count}/4 个维度），缺失维度未按 0 分计。"
    if overall_score is None and valid_count >= 2 and valid_weight < 0.60:
        summary["headline_base"] = "有效维度权重不足 60%，总分显示数据不足，不输出正式总分。"

    # replace only current-version snapshot
    old_runs = list(session.execute(select(AssessmentRun.id).where(
        AssessmentRun.algorithm_version == algorithm_version,
        AssessmentRun.rule_version == rule_version,
    )).scalars())
    if old_runs:
        session.execute(delete(FactorAssessment).where(FactorAssessment.assessment_run_id.in_(old_runs)))
        session.execute(delete(DimensionAssessment).where(DimensionAssessment.assessment_run_id.in_(old_runs)))
        session.execute(delete(AssessmentRun).where(AssessmentRun.id.in_(old_runs)))
    # keep rule version record in scoring_rule_versions
    existing_rule = session.execute(select(ScoringRuleVersion).where(
        ScoringRuleVersion.rule_version == rule_version,
        ScoringRuleVersion.algorithm_version == algorithm_version,
    )).scalars().first()
    if existing_rule is None:
        session.add(ScoringRuleVersion(
            rule_version=rule_version,
            algorithm_version=algorithm_version,
            config_json=rules,
            config_path=rules_path(),
            effective_from=date.fromisoformat(rules["effective_from"]),
            change_summary=rules.get("change_summary", "V3.0 initial scoring configuration")[:1000],
        ))
    run = AssessmentRun(
        evaluation_date=latest,
        period_start=current_start,
        period_end=latest,
        algorithm_version=algorithm_version,
        rule_version=rule_version,
        overall_score=overall_score,
        overall_rating=overall_rating,
        valid_dimension_count=valid_count,
        valid_dimension_weight=round(valid_weight, 4),
        status=overall_status,
        data_coverage=data_coverage,
        summary_json=summary,
    )
    session.add(run)
    session.flush()
    for dim in dimension_records:
        session.add(DimensionAssessment(assessment_run_id=run.id, **dim))
    for rec in factor_records:
        session.add(FactorAssessment(assessment_run_id=run.id, **rec))
    session.flush()
    return {
        "run_id": run.id, "evaluation_date": latest.isoformat(),
        "overall_score": overall_score, "overall_rating": overall_rating,
        "valid_dimension_count": valid_count,
        "status": overall_status,
        "dimension_scores": {d["dimension_key"]: d["score"] for d in dimension_records},
        "factor_count": len(factor_records),
        "included_factor_count": sum(1 for r in factor_records if r.get("included_in_dimension")),
    }
