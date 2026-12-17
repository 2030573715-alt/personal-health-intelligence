#!/usr/bin/env python3
"""Read-only verification of Phase 4 daily metrics and baselines on actual data."""
from __future__ import annotations

import sqlite3
import statistics
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT / "backend"))

from app.analytics.metrics import (  # noqa: E402
    BASELINE_ALGORITHM_VERSION,
    DAILY_ALGORITHM_VERSION,
    METRICS,
    WATCH,
    get_metric,
    is_plausible,
)
from app.analytics.daily_metrics import source_group  # noqa: E402

DB = PROJECT / "data" / "phi.db"
SLEEP_TYPE = "HKCategoryTypeIdentifierSleepAnalysis"
ASLEEP = {
    "HKCategoryValueSleepAnalysisAsleepCore",
    "HKCategoryValueSleepAnalysisAsleepDeep",
    "HKCategoryValueSleepAnalysisAsleepREM",
    "HKCategoryValueSleepAnalysisAsleepUnspecified",
}


def percentile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    pos = (len(ordered) - 1) * fraction
    lo = int(pos)
    hi = min(lo + 1, len(ordered) - 1)
    weight = pos - lo
    return ordered[lo] * (1 - weight) + ordered[hi] * weight


def main() -> int:
    failures: list[str] = []
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    daily_count = con.execute("select count(*) from daily_metrics").fetchone()[0]
    baseline_count = con.execute("select count(*) from health_baselines").fetchone()[0]
    print("daily_metrics", daily_count, "health_baselines", baseline_count)
    print("daily algorithm versions", dict(con.execute("select algorithm_version, count(*) from daily_metrics group by algorithm_version").fetchall()))
    print("baseline algorithm versions", dict(con.execute("select algorithm_version, count(*) from health_baselines group by algorithm_version").fetchall()))

    zero_samples = con.execute("select count(*) from daily_metrics where sample_count <= 0").fetchone()[0]
    print("daily zero/negative sample_count", zero_samples)
    if zero_samples:
        failures.append("daily metrics with sample_count <= 0")

    for key, definition in METRICS.items():
        field_name = definition.value_field
        nulls = con.execute(
            f"select count(*) from daily_metrics where metric=? and {field_name} is null",
            (key,),
        ).fetchone()[0]
        if nulls:
            failures.append(f"{key}: {nulls} rows with null {field_name}")

    # Plausibility check (values outside the documented range remain visible
    # but should be excluded by baseline; here we report daily violations).
    implausible: dict[str, int] = {}
    for key, definition in METRICS.items():
        rows = con.execute(
            "select value_mean, value_sum from daily_metrics where metric=?", (key,)
        ).fetchall()
        field_idx = 0 if definition.value_field == "value_mean" else 1
        bad = sum(1 for row in rows if not is_plausible(definition, float(row[field_idx])))
        if bad:
            implausible[key] = bad
    print("daily implausible values", implausible)

    # Step merge must reproduce the evaluated 8,205,600.7 total / 1,057 days.
    steps = con.execute("select round(sum(value_sum),1), count(*) from daily_metrics where metric='steps'").fetchone()
    print("steps total/days", tuple(steps))
    if tuple(steps) != (8205600.7, 1057):
        failures.append("step merge total/days changed")

    # Heart-rate random day: recompute from raw watch-priority records.
    dates = [row[0] for row in con.execute("select local_date from daily_metrics where metric='heart_rate' order by local_date").fetchall()]
    import random

    random.seed(20261217)
    for day in random.sample(dates, 3):
        rows = con.execute(
            "select source_name, device_name, value_numeric from health_samples "
            "where sample_type='HKQuantityTypeIdentifierHeartRate' and local_date=?",
            (day,),
        ).fetchall()
        groups: dict[int, list[float]] = {WATCH: [], 1: [], 0: []}
        for row in rows:
            groups[source_group(row["source_name"], row["device_name"])].append(float(row["value_numeric"]))
        chosen = next((groups[g] for g in (WATCH, 1, 0) if groups[g]), [])
        daily = con.execute("select value_mean, sample_count from daily_metrics where metric='heart_rate' and local_date=?", (day,)).fetchone()
        same = chosen and len(chosen) == daily["sample_count"] and abs(statistics.mean(chosen) - daily["value_mean"]) < 1e-9
        print("heart_rate trace", day, "raw_n", len(chosen), "db_n", daily["sample_count"], "mean", daily["value_mean"], "ok", bool(same))
        if not same:
            failures.append(f"heart_rate recompute mismatch {day}")

    # One sleep night recompute from raw records (waking-date attribution).
    raw_sleep_rows = con.execute(
        "select start_time_utc,end_time_utc,value_text,source_name,device_name,original_tz_offset_minutes "
        "from health_samples where sample_type=?", (SLEEP_TYPE,)
    ).fetchall()
    grouped = {}
    for row in raw_sleep_rows:
        end = datetime.fromisoformat(row["end_time_utc"]) + timedelta(minutes=row["original_tz_offset_minutes"] or 480)
        if end.date() == date(2026, 12, 15):
            grouped.setdefault(source_group(row["source_name"], row["device_name"]), []).append(row)
    chosen_group = next((g for g in (WATCH, 1, 0) if g in grouped and any(r["value_text"] in ASLEEP for r in grouped[g])), None)
    raw_sleep = sum(
        (datetime.fromisoformat(r["end_time_utc"]) - datetime.fromisoformat(r["start_time_utc"])).total_seconds() / 60
        for r in grouped.get(chosen_group, [])
        if r["value_text"] in ASLEEP
    )
    daily_sleep = con.execute("select value_sum, sample_count from daily_metrics where metric='sleep_total' and local_date='2026-12-15'").fetchone()
    raw_sleep_n = sum(1 for r in grouped.get(chosen_group, []) if r["value_text"] in ASLEEP)
    sleep_ok = abs(raw_sleep - (daily_sleep["value_sum"] or 0)) < 0.001 and raw_sleep_n == daily_sleep["sample_count"]
    print("sleep_total trace 2026-12-15", "raw", round(raw_sleep, 3), "db", daily_sleep["value_sum"], "raw_n", raw_sleep_n, "db_n", daily_sleep["sample_count"], "ok", sleep_ok)
    if not sleep_ok:
        failures.append("sleep_total recompute mismatch")

    # One ActivitySummary day must use the summary, not raw record addition.
    summary = con.execute("select local_date,active_energy_kcal,exercise_time_min,stand_hours from activity_summaries where local_date='2026-12-15'").fetchone()
    if summary is not None:
        for key, raw in (("active_energy", summary["active_energy_kcal"]), ("exercise_time", summary["exercise_time_min"]), ("stand_hours", summary["stand_hours"])):
            daily = con.execute("select value_sum from daily_metrics where metric=? and local_date='2026-12-15'", (key,)).fetchone()
            ok = daily is not None and raw is not None and abs(daily["value_sum"] - raw) < 1e-9
            print("summary trace", key, "raw", raw, "db", daily["value_sum"] if daily else None, "ok", ok)
            if not ok:
                failures.append(f"summary trace mismatch {key}")

    # Baseline recompute for heart_rate 30d.
    baseline = con.execute(
        "select window_start, window_end, valid_day_count, sample_count, center_value, dispersion_low, dispersion_high "
        "from health_baselines where metric='heart_rate' and window_days=30"
    ).fetchone()
    values = [row[0] for row in con.execute(
        "select value_mean from daily_metrics where metric='heart_rate' and local_date between ? and ?",
        (baseline["window_start"], baseline["window_end"]),
    ).fetchall()]
    med = statistics.median(values)
    p25 = percentile(values, 0.25)
    p75 = percentile(values, 0.75)
    ok = len(values) == baseline["valid_day_count"] and abs(med - baseline["center_value"]) < 1e-9 and abs(p25 - baseline["dispersion_low"]) < 1e-9 and abs(p75 - baseline["dispersion_high"]) < 1e-9
    print("heart_rate 30d baseline recompute", "n", len(values), "median", med, "p25", p25, "p75", p75, "ok", ok)
    if not ok:
        failures.append("heart_rate 30d baseline mismatch")

    insufficient = con.execute("select metric,window_days,valid_day_count from health_baselines where center_value is null order by metric,window_days").fetchall()
    print("insufficient baseline windows", [tuple(row) for row in insufficient])
    sparse = con.execute("select metric,window_days,center_value is null from health_baselines where metric in ('vo2max','oxygen_saturation','sleeping_breathing_disturbances') order by metric,window_days").fetchall()
    print("sparse baselines (metric,window_days,insufficient)", [tuple(row) for row in sparse])

    con.close()
    if failures:
        print("FAILURES", failures)
        return 1
    print("VERIFY_OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
