#!/usr/bin/env python3
"""Independent Phase 8 oracle for the imported Apple Health data.

This script deliberately does NOT import any application analytics code.
It streams the original Apple Health XML, recomputes selected daily metrics
from the raw attributes and compares them with the freshly imported database.
It then independently recomputes all 96 baseline snapshots, all 96 metric
trend assessments, the 20 dimension rows and the 4 overall rows from
daily_metrics using only the documented formulas.

Run:
    backend/.venv/bin/python reports/phase-08/scripts/independent_verification.py \
        --db /tmp/phi-phase8/db/clean.db \
        --xml /Users/a1-6/Downloads/apple_health_export/导出.xml \
        --out /tmp/phi-phase8/logs/independent_verification.json
"""

from __future__ import annotations

import argparse
import json
import math
import re
import statistics
import sys
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from lxml import etree

SHANGHAI = ZoneInfo("Asia/Shanghai")

TARGET_DATES = [
    "2026-12-16",
    "2026-12-10",
    "2026-03-15",
    "2025-11-15",
    "2024-10-20",
    "2026-04-12",
    "2026-04-15",
]

WATCH, PHONE, OTHER = 2, 1, 0

# (HealthKit type, scale, per-day source preference)
POINT_DEFS = {
    "heart_rate": ("HKQuantityTypeIdentifierHeartRate", 1.0, (WATCH, PHONE, OTHER)),
    "resting_heart_rate": ("HKQuantityTypeIdentifierRestingHeartRate", 1.0, (WATCH, PHONE, OTHER)),
    "hrv_sdnn": ("HKQuantityTypeIdentifierHeartRateVariabilitySDNN", 1.0, (WATCH, PHONE, OTHER)),
    "vo2max": ("HKQuantityTypeIdentifierVO2Max", 1.0, (WATCH, PHONE, OTHER)),
    "oxygen_saturation": ("HKQuantityTypeIdentifierOxygenSaturation", 100.0, (WATCH, OTHER, PHONE)),
    "respiratory_rate": ("HKQuantityTypeIdentifierRespiratoryRate", 1.0, (WATCH, PHONE, OTHER)),
    "walking_speed": ("HKQuantityTypeIdentifierWalkingSpeed", 1.0, (PHONE, WATCH, OTHER)),
    "environmental_audio": ("HKQuantityTypeIdentifierEnvironmentalAudioExposure", 1.0, (WATCH, PHONE, OTHER)),
    "headphone_audio": ("HKQuantityTypeIdentifierHeadphoneAudioExposure", 1.0, (PHONE, WATCH, OTHER)),
    "wrist_temperature": ("HKQuantityTypeIdentifierAppleSleepingWristTemperature", 1.0, (WATCH, PHONE, OTHER)),
    "sleeping_breathing_disturbances": ("HKQuantityTypeIdentifierAppleSleepingBreathingDisturbances", 1.0, (WATCH, PHONE, OTHER)),
}
TYPE_TO_POINT = {typ: (key, scale, pref) for key, (typ, scale, pref) in POINT_DEFS.items()}

SLEEP_TYPE = "HKCategoryTypeIdentifierSleepAnalysis"
STEP_TYPE = "HKQuantityTypeIdentifierStepCount"
SLEEP_CATEGORIES = {
    "HKCategoryValueSleepAnalysisAsleepCore": "sleep_core",
    "HKCategoryValueSleepAnalysisAsleepDeep": "sleep_deep",
    "HKCategoryValueSleepAnalysisAsleepREM": "sleep_rem",
    "HKCategoryValueSleepAnalysisAsleepUnspecified": None,
    "HKCategoryValueSleepAnalysisAwake": "sleep_awake",
    "HKCategoryValueSleepAnalysisInBed": "sleep_inbed",
}
ASLEEP = {
    "HKCategoryValueSleepAnalysisAsleepCore",
    "HKCategoryValueSleepAnalysisAsleepDeep",
    "HKCategoryValueSleepAnalysisAsleepREM",
    "HKCategoryValueSleepAnalysisAsleepUnspecified",
}
SLEEP_METRIC_CATEGORIES = {
    "sleep_total": ASLEEP,
    "sleep_core": {"HKCategoryValueSleepAnalysisAsleepCore"},
    "sleep_deep": {"HKCategoryValueSleepAnalysisAsleepDeep"},
    "sleep_rem": {"HKCategoryValueSleepAnalysisAsleepREM"},
    "sleep_awake": {"HKCategoryValueSleepAnalysisAwake"},
    "sleep_inbed": {"HKCategoryValueSleepAnalysisInBed"},
}

# Documented metric definitions copied from docs/algorithm/daily-metrics.md
# and docs/algorithm/baselines.md (value field, inclusive plausible range,
# extra sparse-metric minimum valid days).
METRIC_DEFS = {
    "heart_rate": ("mean", 20, 250, 0),
    "resting_heart_rate": ("mean", 20, 200, 0),
    "hrv_sdnn": ("mean", 1, 500, 0),
    "sleep_total": ("sum", 0, 1440, 0),
    "steps": ("sum", 0, 200000, 0),
    "active_energy": ("sum", 0, 5000, 0),
    "exercise_time": ("sum", 0, 1440, 0),
    "workout_count": ("sum", 0, 100, 0),
    "workout_duration": ("sum", 0, 1440, 0),
    "workout_distance": ("sum", 0, 500, 0),
    "vo2max": ("mean", 5, 90, 20),
    "oxygen_saturation": ("mean", 50, 100, 20),
    "sleep_core": ("sum", 0, 1440, 0),
    "sleep_deep": ("sum", 0, 1440, 0),
    "sleep_rem": ("sum", 0, 1440, 0),
    "sleep_awake": ("sum", 0, 1440, 0),
    "sleep_inbed": ("sum", 0, 1440, 0),
    "stand_hours": ("sum", 0, 24, 0),
    "respiratory_rate": ("mean", 4, 60, 0),
    "walking_speed": ("mean", 0, 10, 0),
    "environmental_audio": ("mean", 20, 140, 0),
    "headphone_audio": ("mean", 0, 140, 0),
    "wrist_temperature": ("mean", 30, 43, 20),
    "sleeping_breathing_disturbances": ("mean", 0, 100, 20),
}

# Documented trend-v1 rule table (direction, target_low, target_high, min_scale).
RULES = {
    "heart_rate": ("lower_is_better", None, None, 1.0),
    "resting_heart_rate": ("lower_is_better", None, None, 1.0),
    "hrv_sdnn": ("higher_is_better", None, None, 1.0),
    "sleep_total": ("toward_target", 420, 540, 10.0),
    "steps": ("higher_is_better", None, None, 100.0),
    "active_energy": ("higher_is_better", None, None, 10.0),
    "exercise_time": ("higher_is_better", None, None, 5.0),
    "workout_count": ("higher_is_better", None, None, 0.25),
    "workout_duration": ("higher_is_better", None, None, 5.0),
    "workout_distance": ("higher_is_better", None, None, 0.25),
    "vo2max": ("higher_is_better", None, None, 0.5),
    "oxygen_saturation": ("toward_target", 95, 100, 0.25),
    "sleep_core": ("context_dependent", None, None, 5.0),
    "sleep_deep": ("context_dependent", None, None, 5.0),
    "sleep_rem": ("context_dependent", None, None, 5.0),
    "sleep_awake": ("lower_is_better", None, None, 5.0),
    "sleep_inbed": ("context_dependent", None, None, 5.0),
    "stand_hours": ("higher_is_better", None, None, 0.5),
    "respiratory_rate": ("context_dependent", None, None, 0.5),
    "walking_speed": ("higher_is_better", None, None, 0.1),
    "environmental_audio": ("lower_is_better", None, None, 1.0),
    "headphone_audio": ("lower_is_better", None, None, 1.0),
    "wrist_temperature": ("context_dependent", None, None, 0.1),
    "sleeping_breathing_disturbances": ("lower_is_better", None, None, 0.25),
}

DIMENSIONS = {
    "heart": ("heart_rate", "resting_heart_rate", "hrv_sdnn"),
    "sleep": ("sleep_total", "sleep_core", "sleep_deep", "sleep_rem", "sleep_awake", "sleep_inbed"),
    "fitness": ("vo2max", "workout_count", "workout_duration", "workout_distance", "exercise_time"),
    "activity": ("steps", "active_energy", "stand_hours", "walking_speed"),
    "vitality": (
        "oxygen_saturation", "respiratory_rate", "wrist_temperature",
        "sleeping_breathing_disturbances", "environmental_audio", "headphone_audio",
    ),
}
DIM_MAP = {metric: dim for dim, members in DIMENSIONS.items() for metric in members}
LABEL_PRIORITY = ("out_of_baseline", "declining", "fluctuating", "insufficient_data", "improving", "stable")
MIN_VALID = {"7": 4, "30": 15, "90": 45, "365": 180, "all": 30}

DEVICE_NAME_RE = re.compile(
    r"(?:^|,\s*)name:\s*(.*?)(?=,\s*(?:name|manufacturer|model|hardware|software|creation date):|>)"
)


def parse_dt(text: str | None) -> datetime:
    return datetime.strptime((text or "").strip(), "%Y-%m-%d %H:%M:%S %z")


def utc_naive(value: datetime) -> datetime:
    return value.astimezone(timezone.utc).replace(tzinfo=None)


def source_group(source_name: str | None, device_name: str | None) -> int:
    source = (source_name or "").lower()
    device = (device_name or "").lower()
    if "iwatch" in source or "watch" in source or "apple watch" in device:
        return WATCH
    if "iphone" in source or "iphone" in device:
        return PHONE
    return OTHER


def device_name_of(device_attr: str | None) -> str:
    match = DEVICE_NAME_RE.search(device_attr or "")
    return match.group(1).strip() if match else ""


def to_km(unit: str | None, value: float) -> float | None:
    unit = (unit or "").strip().lower()
    if unit == "km":
        return value
    if unit == "mi":
        return value * 1.609344
    if unit == "m":
        return value / 1000.0
    if unit == "cm":
        return value / 100000.0
    return None


def minute_pieces(local_start: datetime, local_end: datetime):
    if local_end < local_start:
        return
    if local_end == local_start:
        yield local_start.replace(second=0, microsecond=0), 1.0
        return
    total = (local_end - local_start).total_seconds()
    if total <= 0:
        return
    cursor = local_start.replace(second=0, microsecond=0)
    while cursor < local_end:
        nxt = cursor + timedelta(minutes=1)
        overlap = (min(local_end, nxt) - max(local_start, cursor)).total_seconds()
        if overlap > 0:
            yield cursor, overlap / total
        cursor = nxt


def percentile(ordered: list[float], fraction: float) -> float | None:
    if not ordered:
        return None
    if len(ordered) == 1:
        return float(ordered[0])
    position = (len(ordered) - 1) * fraction
    lo = int(position)
    hi = min(lo + 1, len(ordered) - 1)
    weight = position - lo
    return float(ordered[lo] * (1 - weight) + ordered[hi] * weight)


def close(a, b, rel: float = 1e-7, abs_tol: float = 1e-7) -> bool:
    if a is None or b is None:
        return a is None and b is None
    return abs(float(a) - float(b)) <= max(abs_tol, rel * max(abs(float(a)), abs(float(b))))


class Report:
    def __init__(self) -> None:
        self.mismatches: list[str] = []
        self.checks = 0

    def check(self, condition: bool, label: str) -> None:
        self.checks += 1
        if not condition:
            self.mismatches.append(label)

    def eq(self, actual, expected, label: str) -> None:
        self.check(actual == expected, f"{label}: expected {expected!r}, got {actual!r}")

    def near(self, actual, expected, label: str, rel: float = 1e-7, abs_tol: float = 1e-7) -> None:
        self.checks += 1
        if not close(actual, expected, rel=rel, abs_tol=abs_tol):
            self.mismatches.append(f"{label}: expected {expected!r}, got {actual!r}")


def scan_raw(xml_path: Path, targets: set[str]) -> dict:
    raw = {
        "top_records": 0,
        "nested_records": 0,
        "type_counts": Counter(),
        "source_counts": Counter(),
        "workouts": 0,
        "activity_summaries": 0,
    }
    point: dict[str, dict[str, dict[int, list[float]]]] = defaultdict(
        lambda: defaultdict(lambda: defaultdict(list))
    )
    sleep: dict[str, dict[int, dict[str, list[float]]]] = defaultdict(
        lambda: defaultdict(lambda: defaultdict(lambda: [0.0, 0.0]))
    )
    step_records: list[tuple[int, datetime, datetime, float, int]] = []
    summaries: dict[str, list[dict[str, float | None]]] = defaultdict(list)
    workouts: dict[str, dict[str, float]] = defaultdict(
        lambda: {"count": 0.0, "duration": 0.0, "duration_count": 0.0,
                 "distance": 0.0, "distance_count": 0.0}
    )
    step_idx = 0
    target_dates_set = {date.fromisoformat(x) for x in targets}

    for _event, el in etree.iterparse(str(xml_path), events=("end",), recover=False):
        tag = el.tag
        if not isinstance(tag, str):
            continue
        if tag == "Record":
            parent = el.getparent()
            top_level = parent is not None and parent.tag == "HealthData"
            if top_level:
                raw["top_records"] += 1
                sample_type = el.get("type")
                if sample_type:
                    raw["type_counts"][sample_type] += 1
                    raw["source_counts"][el.get("sourceName") or ""] += 1
                    if sample_type in TYPE_TO_POINT:
                        metric, scale, _pref = TYPE_TO_POINT[sample_type]
                        try:
                            start = parse_dt(el.get("startDate"))
                            end = parse_dt(el.get("endDate"))
                            local_day = start.date().isoformat()
                            if local_day not in targets or end < start:
                                raise ValueError("not selected")
                            number = float(el.get("value"))
                            if not math.isfinite(number):
                                raise ValueError("non-finite")
                        except (TypeError, ValueError, OverflowError):
                            pass
                        else:
                            group = source_group(el.get("sourceName"), device_name_of(el.get("device")))
                            point[metric][local_day][group].append(number * scale)
                    elif sample_type == SLEEP_TYPE:
                        try:
                            category = el.get("value")
                            if category not in SLEEP_CATEGORIES:
                                continue
                            start = parse_dt(el.get("startDate"))
                            end = parse_dt(el.get("endDate"))
                            duration = (utc_naive(end) - utc_naive(start)).total_seconds() / 60
                            if duration <= 0:
                                continue
                            offset = start.utcoffset()
                            offset_minutes = int(offset.total_seconds() // 60) if offset else 480
                            night = (utc_naive(end) + timedelta(minutes=offset_minutes)).date().isoformat()
                            if night not in targets:
                                continue
                        except (TypeError, ValueError, OverflowError):
                            pass
                        else:
                            group = source_group(el.get("sourceName"), device_name_of(el.get("device")))
                            bucket = sleep[night][group][category]
                            bucket[0] += duration
                            bucket[1] += 1
                    elif sample_type == STEP_TYPE:
                        try:
                            number = float(el.get("value"))
                            if not math.isfinite(number) or number < 0:
                                raise ValueError("invalid step value")
                            start = parse_dt(el.get("startDate"))
                            end = parse_dt(el.get("endDate"))
                            offset = start.utcoffset()
                            offset_minutes = int(offset.total_seconds() // 60) if offset else 480
                            local_start = utc_naive(start) + timedelta(minutes=offset_minutes)
                            local_end = utc_naive(end) + timedelta(minutes=offset_minutes)
                            intersects = (
                                local_end.date() >= min(target_dates_set)
                                and local_start.date() <= max(target_dates_set)
                            )
                        except (TypeError, ValueError, OverflowError):
                            pass
                        else:
                            step_idx += 1
                            if intersects and local_end >= local_start:
                                group = source_group(el.get("sourceName"), device_name_of(el.get("device")))
                                step_records.append((step_idx, local_start, local_end, number, group))
            else:
                raw["nested_records"] += 1
            if parent is not None:
                parent.remove(el)
        elif tag == "Workout":
            raw["workouts"] += 1
            try:
                start = parse_dt(el.get("startDate"))
                local_day = start.astimezone(SHANGHAI).date().isoformat()
            except (TypeError, ValueError, OverflowError):
                local_day = None
            if local_day in targets:
                bucket = workouts[local_day]
                bucket["count"] += 1
                duration_raw = el.get("duration")
                if duration_raw is not None:
                    try:
                        duration = float(duration_raw)
                        unit = (el.get("durationUnit") or "min").lower()
                        if unit == "sec":
                            duration /= 60.0
                        bucket["duration"] += duration
                        bucket["duration_count"] += 1
                    except ValueError:
                        pass
                distance_total = 0.0
                has_distance = False
                for child in el:
                    if child.tag != "WorkoutStatistics":
                        continue
                    if child.get("type") != "HKQuantityTypeIdentifierDistanceWalkingRunning":
                        continue
                    try:
                        converted = to_km(child.get("unit"), float(child.get("sum") or 0))
                    except ValueError:
                        converted = None
                    if converted is not None:
                        distance_total += converted
                        has_distance = True
                distance = round(distance_total, 6) if has_distance else None
                if not has_distance and el.get("totalDistance") is not None:
                    try:
                        distance = to_km(el.get("totalDistanceUnit"), float(el.get("totalDistance")))
                    except ValueError:
                        distance = None
                if distance is not None:
                    bucket["distance"] += distance
                    bucket["distance_count"] += 1
            parent = el.getparent()
            if parent is not None:
                parent.remove(el)
        elif tag == "ActivitySummary":
            raw["activity_summaries"] += 1
            raw_day = el.get("dateComponents")
            if raw_day in targets:
                def num(name: str) -> float | None:
                    text = el.get(name)
                    if text in (None, ""):
                        return None
                    try:
                        return float(text)
                    except ValueError:
                        return None

                summaries[raw_day].append(
                    {
                        "active_energy": num("activeEnergyBurned"),
                        "exercise_time": num("appleExerciseTime"),
                        "stand_hours": num("appleStandHours"),
                    }
                )
            parent = el.getparent()
            if parent is not None:
                parent.remove(el)
        if el.tag in {"Record", "Workout", "ActivitySummary"}:
            el.clear()

    expected: dict[tuple[str, str], dict] = {}

    # Point metrics.
    for metric, (_typ, _scale, preference) in POINT_DEFS.items():
        for day_s in targets:
            groups = point.get(metric, {}).get(day_s)
            if not groups:
                continue
            chosen = None
            for group in preference:
                if groups.get(group):
                    chosen = groups[group]
                    break
            if not chosen:
                continue
            expected[(day_s, metric)] = {
                "value_mean": sum(chosen) / len(chosen),
                "value_median": float(statistics.median(chosen)),
                "value_min": min(chosen),
                "value_max": max(chosen),
                "value_sum": None,
                "sample_count": len(chosen),
            }

    # Sleep metrics.
    for night in targets:
        for metric, categories in SLEEP_METRIC_CATEGORIES.items():
            selected = None
            for group in (WATCH, PHONE, OTHER):
                group_bucket = sleep.get(night, {}).get(group, {})
                relevant = [group_bucket[c] for c in categories if c in group_bucket]
                if relevant:
                    selected = relevant
                    break
            if selected is None:
                continue
            expected[(night, metric)] = {
                "value_sum": round(sum(item[0] for item in selected), 3),
                "sample_count": sum(int(item[1]) for item in selected),
            }

    # Step metrics (per-minute source priority).
    # Per-minute buckets keep only groups that had a Record overlapping the
    # minute (even value=0). The documented rule is priority order Watch >
    # iPhone > other for the *present* groups, so we deliberately choose the
    # highest-priority present group key (like the product rule), not the
    # group with the largest raw contribution.
    minute_totals: dict[datetime, dict[int, float]] = {}
    for _idx, local_start, local_end, value, group in step_records:
        for minute, fraction in minute_pieces(local_start, local_end):
            if minute.date().isoformat() not in targets:
                continue
            totals = minute_totals.setdefault(minute, {})
            totals[group] = totals.get(group, 0.0) + value * fraction
    chosen_group: dict[datetime, int] = {}
    daily_total: dict[str, float] = defaultdict(float)
    for minute, totals in minute_totals.items():
        group = max(totals)
        chosen_group[minute] = group
        daily_total[minute.date().isoformat()] += totals[group]
    used_ids: dict[str, set[int]] = defaultdict(set)
    for idx, local_start, local_end, _value, group in step_records:
        for minute, _fraction in minute_pieces(local_start, local_end):
            if chosen_group.get(minute) == group:
                used_ids[minute.date().isoformat()].add(idx)
    for day_s, total in daily_total.items():
        expected[(day_s, "steps")] = {
            "value_sum": round(total, 3),
            "sample_count": len(used_ids.get(day_s, set())),
        }

    # ActivitySummary metrics (all target dates have a summary).
    for day_s, rows in summaries.items():
        for metric in ("active_energy", "exercise_time", "stand_hours"):
            values = [row[metric] for row in rows if row[metric] is not None]
            if not values:
                continue
            expected[(day_s, metric)] = {"value_sum": sum(values), "sample_count": len(values)}

    # Workout metrics.
    for day_s, bucket in workouts.items():
        expected[(day_s, "workout_count")] = {
            "value_sum": bucket["count"],
            "sample_count": int(bucket["count"]),
        }
        if bucket["duration_count"]:
            expected[(day_s, "workout_duration")] = {
                "value_sum": bucket["duration"],
                "sample_count": int(bucket["duration_count"]),
            }
        if bucket["distance_count"]:
            expected[(day_s, "workout_distance")] = {
                "value_sum": bucket["distance"],
                "sample_count": int(bucket["distance_count"]),
            }

    return {
        "raw": raw,
        "expected": expected,
        "minute_bucket_count": len(minute_totals),
    }


def check_raw_vs_db(report: Report, raw: dict, conn, expected: dict) -> dict:
    db_samples = conn.execute("select count(*) from health_samples").fetchone()[0]
    report.eq(db_samples, raw["top_records"], "health_samples count == raw top-level records")
    db_types = conn.execute("select count(distinct sample_type) from health_samples").fetchone()[0]
    report.eq(db_types, len(raw["type_counts"]), "distinct HealthKit sample types")
    db_sources = conn.execute("select count(distinct source_name) from health_samples").fetchone()[0]
    report.eq(db_sources, len(raw["source_counts"]), "distinct source names")
    db_workouts = conn.execute("select count(*) from workouts").fetchone()[0]
    report.eq(db_workouts, raw["workouts"], "workouts count")
    db_summaries = conn.execute("select count(*) from activity_summaries").fetchone()[0]
    report.eq(db_summaries, raw["activity_summaries"], "activity_summaries count")
    return {
        "raw_top_level_records": raw["top_records"],
        "raw_nested_records": raw["nested_records"],
        "raw_distinct_sample_types": len(raw["type_counts"]),
        "raw_distinct_sources": len(raw["source_counts"]),
        "raw_workouts": raw["workouts"],
        "raw_activity_summaries": raw["activity_summaries"],
        "db_health_samples": db_samples,
        "db_distinct_types": db_types,
        "db_distinct_sources": db_sources,
        "db_workouts": db_workouts,
        "db_activity_summaries": db_summaries,
        "expected_daily_rows": len(expected),
    }


def check_daily_rows(report: Report, conn, expected: dict) -> dict:
    placeholders = ",".join("?" for _ in TARGET_DATES)
    rows = conn.execute(
        f"select local_date,metric,value_mean,value_median,value_min,value_max,value_sum,sample_count "
        f"from daily_metrics where local_date in ({placeholders})",
        TARGET_DATES,
    ).fetchall()
    db = {(row[0], row[1]): row for row in rows}
    seen = 0
    for (day_s, metric), exp in sorted(expected.items()):
        seen += 1
        row = db.get((day_s, metric))
        if row is None:
            report.mismatches.append(f"daily {day_s} {metric}: oracle produced a row but DB has none")
            report.checks += 1
            continue
        fields = {
            "value_mean": 2, "value_median": 3, "value_min": 4, "value_max": 5,
            "value_sum": 6, "sample_count": 7,
        }
        for field, idx in fields.items():
            if field not in exp:
                continue
            if field == "sample_count":
                report.eq(int(row[idx]) if row[idx] is not None else None, exp[field],
                          f"daily {day_s} {metric} {field}")
            else:
                report.near(row[idx], exp[field], f"daily {day_s} {metric} {field}")
    for key in sorted(set(db) - set(expected)):
        report.checks += 1
        report.mismatches.append(f"daily {key[0]} {key[1]}: unexpected DB row (no oracle value)")
    dims = sorted({DIM_MAP[metric] for _day, metric in db if metric in DIM_MAP})
    return {
        "dates_checked": TARGET_DATES,
        "dimensions_covered": dims,
        "oracle_rows": seen,
        "db_rows_in_selected_dates": len(db),
        "metrics_per_date": {
            day_s: sorted(metric for d, metric in db if d == day_s) for day_s in TARGET_DATES
        },
    }


def load_daily(conn):
    result: dict[str, list[tuple[date, float | None, int]]] = defaultdict(list)
    for row in conn.execute(
        "select local_date,metric,value_mean,value_sum,sample_count from daily_metrics order by local_date"
    ):
        metric = row[1]
        field = METRIC_DEFS[metric][0]
        value = row[2] if field == "mean" else row[3]
        result[metric].append((date.fromisoformat(row[0]), value, int(row[4])))
    return result


def collect(daily, metric: str, start: date, end: date) -> dict:
    field, low, high, _extra = METRIC_DEFS[metric]
    rows = [(day, value, count) for day, value, count in daily.get(metric, [])
            if start <= day <= end]
    values = []
    sample_count = 0
    for day, value, count in rows:
        if value is None or count <= 0 or not (low <= float(value) <= high):
            continue
        values.append((day, float(value)))
        sample_count += count
    numbers = [v for _d, v in values]
    ordered = sorted(numbers)
    return {
        "values": values,
        "raw_days": len(rows),
        "excluded_days": len(rows) - len(values),
        "calendar_days": (end - start).days + 1,
        "valid_days": len(values),
        "sample_count": sample_count,
        "median": float(statistics.median(numbers)) if numbers else None,
        "mean": float(statistics.mean(numbers)) if numbers else None,
        "q1": percentile(ordered, 0.25),
        "q3": percentile(ordered, 0.75),
        "min": min(numbers) if numbers else None,
        "max": max(numbers) if numbers else None,
    }


def baseline_all(daily, metric: str, end_date: date) -> dict | None:
    rows = daily.get(metric, [])
    eligible_dates = [day for day, _v, _c in rows if day <= end_date]
    if not eligible_dates:
        return None
    start = min(eligible_dates)
    values = collect(daily, metric, start, end_date)
    field, _low, _high, extra = METRIC_DEFS[metric]
    minimum = max(MIN_VALID["all"], extra)
    sufficient = values["valid_days"] >= minimum
    ordered = sorted(v for _d, v in values["values"])
    center = percentile(ordered, 0.5) if sufficient else None
    p25 = percentile(ordered, 0.25) if sufficient else None
    p75 = percentile(ordered, 0.75) if sufficient else None
    return {
        **values,
        "window_start": start,
        "window_end": end_date,
        "minimum_valid_days": minimum,
        "sufficient": sufficient,
        "center_value": center,
        "p25": p25,
        "p75": p75,
    }


def required(metric: str, window: str) -> int:
    return max(MIN_VALID[window], METRIC_DEFS[metric][3])


def direction_change_z(direction, current, reference, scale, target_low, target_high):
    if current is None or reference is None or scale is None or scale <= 0:
        return None
    if direction == "higher_is_better":
        return (current - reference) / scale
    if direction == "lower_is_better":
        return -(current - reference) / scale
    if direction == "toward_target":
        def dist(value):
            if value < target_low:
                return float(target_low - value)
            if value > target_high:
                return float(value - target_high)
            return 0.0
        return (dist(reference) - dist(current)) / scale
    return None


def theil_sen(values):
    if len(values) < 2:
        return None
    slopes = []
    for i, (day0, v0) in enumerate(values):
        for day1, v1 in values[i + 1:]:
            gap = (day1 - day0).days
            if gap > 0:
                slopes.append((v1 - v0) / gap)
    return float(statistics.median(slopes)) if slopes else None


def sign_changes(values):
    changes = 0
    previous_sign = 0
    for (_d0, a), (_d1, b) in zip(values, values[1:]):
        diff = b - a
        sign = 1 if diff > 0 else -1 if diff < 0 else 0
        if sign and previous_sign and sign != previous_sign:
            changes += 1
        if sign:
            previous_sign = sign
    return changes


def oracle_trend(daily, metric: str, window: str, end: date) -> dict:
    days = int(window)
    direction, target_low, target_high, min_scale = RULES[metric]
    start = end - timedelta(days=days - 1)
    ref_end = start - timedelta(days=1)
    ref_start = ref_end - timedelta(days=days - 1)
    current = collect(daily, metric, start, end)
    reference = collect(daily, metric, ref_start, ref_end)
    baseline = baseline_all(daily, metric, ref_end)
    minimum = required(metric, window)
    reasons = []
    if current["valid_days"] < minimum:
        reasons.append("current")
    if reference["valid_days"] < minimum:
        reasons.append("reference")
    if baseline is None:
        reasons.append("no_baseline")
    elif not baseline["sufficient"]:
        reasons.append("baseline")
    scale = None
    if baseline is not None and baseline["center_value"] is not None:
        iqr = (baseline["p75"] or 0.0) - (baseline["p25"] or 0.0)
        scale = max(iqr / 1.349, min_scale)
    deviation = None
    if (current["median"] is not None and baseline is not None
            and baseline["center_value"] is not None and scale is not None):
        deviation = (current["median"] - baseline["center_value"]) / scale
    dz = direction_change_z(direction, current["median"], reference["median"], scale,
                           target_low, target_high)
    slope = theil_sen(current["values"])
    fluctuation = {"evaluated": False, "fluctuating": False}
    if (current["median"] is not None and reference["median"] is not None
            and baseline is not None and baseline["center_value"] is not None
            and scale is not None and scale > 0):
        center = baseline["center_value"]
        z_values = [(value - center) / scale for _d, value in current["values"]]
        high_days = sum(1 for z in z_values if z >= 1.0)
        low_days = sum(1 for z in z_values if z <= -1.0)
        max_side = max(high_days, low_days)
        balance = min(high_days, low_days) / max_side if max_side > 0 else 0.0
        both_sides = high_days >= 2 and low_days >= 2 and balance >= 0.5
        net_z = (current["median"] - reference["median"]) / scale
        slope_window = slope * (days - 1) / scale if slope is not None else None
        opposite = (
            slope_window is not None and net_z * slope_window < 0
            and abs(slope_window) >= 0.75 and abs(net_z) >= 0.5
        )
        fluctuating = (both_sides and abs(net_z) < 1.0) or opposite
        fluctuation = {
            "evaluated": True,
            "high_day_count": high_days,
            "low_day_count": low_days,
            "both_sides": both_sides,
            "balance_ratio": balance,
            "net_z": net_z,
            "slope_over_window_z": slope_window,
            "opposite_slope": opposite,
            "fluctuating": fluctuating,
        }
    out = deviation is not None and abs(deviation) >= 2.5
    sufficient = not reasons
    if not sufficient:
        label = "insufficient_data"
    elif out:
        label = "out_of_baseline"
    elif fluctuation.get("fluctuating"):
        label = "fluctuating"
    elif dz is not None and dz >= 0.5:
        label = "improving"
    elif dz is not None and dz <= -0.5:
        label = "declining"
    else:
        label = "stable"
    return {
        "window": window,
        "period_start": start,
        "period_end": end,
        "reference_start": ref_start,
        "reference_end": ref_end,
        "current": current,
        "reference": reference,
        "baseline": baseline,
        "scale": scale,
        "deviation": deviation,
        "direction_change_z": dz,
        "slope_per_day": slope,
        "fluctuation": fluctuation,
        "sufficient": sufficient,
        "reasons": reasons,
        "label": label,
        "data_sufficiency": "sufficient" if sufficient else "insufficient",
        "sign_changes": sign_changes(current["values"]),
    }


def check_baselines(report: Report, conn, daily) -> dict:
    rows = conn.execute(
        "select metric,window_start,window_end,window_days,center_value,"
        "dispersion_low,dispersion_high,sample_count,valid_day_count,algorithm_version "
        "from health_baselines order by id"
    ).fetchall()
    insufficient = 0
    for row in rows:
        metric = row[0]
        start = date.fromisoformat(row[1])
        end = date.fromisoformat(row[2])
        values = collect(daily, metric, start, end)
        extra = METRIC_DEFS[metric][3]
        # derive the window threshold from the actual window length
        if row[3] >= 365:
            minimum = max(MIN_VALID["365"], extra) if row[3] == 365 else max(MIN_VALID["all"], extra)
        elif row[3] >= 90:
            minimum = max(MIN_VALID["90"], extra)
        else:
            minimum = max(MIN_VALID["30"], extra)
        sufficient = values["valid_days"] >= minimum
        ordered = sorted(v for _d, v in values["values"])
        center = percentile(ordered, 0.5) if sufficient else None
        p25 = percentile(ordered, 0.25) if sufficient else None
        p75 = percentile(ordered, 0.75) if sufficient else None
        if not sufficient:
            insufficient += 1
        label = f"baseline {metric} {start}..{end}"
        report.eq(row[3], (end - start).days + 1, f"{label} window_days")
        report.eq(row[4], center, f"{label} center_value")
        report.eq(row[5], p25, f"{label} p25")
        report.eq(row[6], p75, f"{label} p75")
        report.eq(row[7], values["sample_count"], f"{label} sample_count")
        report.eq(row[8], values["valid_days"], f"{label} valid_day_count")
        report.eq(row[9], "baseline-median-iqr-v1", f"{label} algorithm_version")
    return {"rows_checked": len(rows), "insufficient_rows": insufficient}


def label_priority(labels):
    present = set(labels)
    for label in LABEL_PRIORITY:
        if label in present:
            return label
    return "stable"


def check_trends(report: Report, conn, daily) -> dict:
    rows = conn.execute(
        "select id,dimension,metric,period_start,period_end,current_period_value,"
        "reference_period_value,trend_label,deviation,data_sufficiency,evidence_json "
        "from health_assessments order by id"
    ).fetchall()
    metric_rows = [row for row in rows if row[2] is not None]
    dimension_rows = [row for row in rows if row[2] is None and row[1] in DIMENSIONS]
    overall_rows = [row for row in rows if row[2] is None and row[1] == "overall"]
    oracle_by_window_metric = {}
    labels_count = Counter()
    numeric_checks = 0
    for row in metric_rows:
        _id, dimension, metric, period_start, period_end, current_value, reference_value, \
            trend_label, deviation, sufficiency, evidence_json = row
        evidence = json.loads(evidence_json)
        window = str(evidence["window"])
        end = date.fromisoformat(period_end)
        oracle = oracle_trend(daily, metric, window, end)
        oracle_by_window_metric[(window, metric)] = oracle
        labels_count[oracle["label"]] += 1
        label = f"trend {metric} {window}d"
        report.eq(trend_label, oracle["label"], f"{label} label")
        report.eq(sufficiency, oracle["data_sufficiency"], f"{label} sufficiency")
        report.eq(period_start, oracle["period_start"].isoformat(), f"{label} period_start")
        report.eq(dimension, DIM_MAP[metric], f"{label} dimension")
        report.near(current_value, oracle["current"]["median"], f"{label} current median")
        report.near(reference_value, oracle["reference"]["median"], f"{label} reference median")
        report.near(deviation, oracle["deviation"], f"{label} deviation")
        report.eq(evidence["current"]["valid_days"], oracle["current"]["valid_days"], f"{label} current valid_days")
        report.eq(evidence["reference"]["valid_days"], oracle["reference"]["valid_days"], f"{label} reference valid_days")
        report.eq(
            evidence["baseline"]["valid_day_count"] if evidence.get("baseline") else None,
            oracle["baseline"]["valid_days"] if oracle["baseline"] else None,
            f"{label} baseline valid_days",
        )
        report.near(evidence["baseline"]["center_value"] if evidence.get("baseline") else None,
                    oracle["baseline"]["center_value"] if oracle["baseline"] else None,
                    f"{label} baseline center")
        report.near(evidence["trend"]["direction_change_z"], oracle["direction_change_z"],
                    f"{label} direction_change_z")
        report.near(evidence["trend"]["slope_per_day"], oracle["slope_per_day"], f"{label} slope")
        report.eq(evidence["trend"]["sign_changes"], oracle["sign_changes"], f"{label} sign_changes")
        report.eq(evidence["trend"]["fluctuation"].get("high_day_count"), oracle["fluctuation"].get("high_day_count"),
                  f"{label} high_day_count")
        report.eq(evidence["trend"]["fluctuation"].get("low_day_count"), oracle["fluctuation"].get("low_day_count"),
                  f"{label} low_day_count")
        report.near(evidence["trend"]["fluctuation"].get("net_z"), oracle["fluctuation"].get("net_z"),
                    f"{label} fluctuation net_z")
        report.eq(evidence["trend"]["fluctuation"].get("fluctuating", False),
                  oracle["fluctuation"].get("fluctuating", False), f"{label} fluctuating")
        numeric_checks += 12

    def check_aggregate(row, expected_members, label: str) -> None:
        evidence = json.loads(row[10])
        window = str(evidence["window"])
        labels = [oracle_by_window_metric[(window, m)]["label"] for m in expected_members]
        sufficient = sum(
            1 for m in expected_members if oracle_by_window_metric[(window, m)]["sufficient"]
        )
        if sufficient == len(expected_members):
            suff = "sufficient"
        elif sufficient == 0:
            suff = "insufficient"
        else:
            suff = "partial"
        report.eq(row[7], label_priority(labels), f"{label} trend_label")
        report.eq(row[9], suff, f"{label} data_sufficiency")
        report.eq(evidence.get("label_counts"), dict(Counter(labels)), f"{label} label_counts")

    for row in dimension_rows:
        check_aggregate(row, DIMENSIONS[row[1]], f"dimension {row[1]}")
    if overall_rows:
        check_aggregate(overall_rows[0], tuple(METRIC_DEFS), "overall")
    return {
        "metric_rows_checked": len(metric_rows),
        "dimension_rows_checked": len(dimension_rows),
        "overall_rows_checked": len(overall_rows),
        "metric_labels_from_oracle": dict(labels_count),
        "evidence_numeric_checks": numeric_checks,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", required=True)
    parser.add_argument("--xml", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    import sqlite3

    conn = sqlite3.connect(args.db)
    conn.execute("pragma foreign_keys=on")
    report = Report()
    targets = set(TARGET_DATES)
    print("scanning raw XML ...", flush=True)
    scanned = scan_raw(Path(args.xml), targets)
    print(f"raw records: {scanned['raw']['top_records']:,}", flush=True)
    raw_counts = check_raw_vs_db(report, scanned["raw"], conn, scanned["expected"])
    daily_summary = check_daily_rows(report, conn, scanned["expected"])
    print("recomputing baselines ...", flush=True)
    daily = load_daily(conn)
    baseline_summary = check_baselines(report, conn, daily)
    print("recomputing trend assessments ...", flush=True)
    trend_summary = check_trends(report, conn, daily)
    result = {
        "ok": not report.mismatches,
        "checks": report.checks,
        "mismatch_count": len(report.mismatches),
        "mismatches": report.mismatches[:80],
        "raw_and_db_counts": raw_counts,
        "daily_sample": daily_summary,
        "baselines": baseline_summary,
        "trends": trend_summary,
        "minute_bucket_count": scanned["minute_bucket_count"],
    }
    Path(args.out).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in result.items() if k not in {"daily_sample", "mismatches"}}, ensure_ascii=False, indent=2))
    if report.mismatches:
        print("FIRST MISMATCHES:")
        for item in report.mismatches[:30]:
            print(" -", item)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
