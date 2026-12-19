#!/usr/bin/env python3
"""Independent V3.0 scoring replay for direct factors, dimensions and overall.

Does not import the application scoring engine. Reads the rules JSON (the
contract under test), daily_metrics and the stored snapshot from SQLite; then
recomputes direct-factor anchor scores and all dimension/overall aggregation.
"""
from __future__ import annotations

import json
import math
import sqlite3
import statistics
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
RULES = json.loads((ROOT / "backend/app/analytics/scoring/rules_v3_0.json").read_text(encoding="utf-8"))
SUM_METRICS = {"sleep_total", "steps", "active_energy", "exercise_time", "workout_count", "workout_duration",
               "workout_distance", "sleep_core", "sleep_deep", "sleep_rem", "sleep_awake", "sleep_inbed", "stand_hours"}


def q(ordered, p):
    if not ordered:
        return None
    if len(ordered) == 1:
        return float(ordered[0])
    pos = (len(ordered) - 1) * p
    lo = int(pos)
    hi = min(lo + 1, len(ordered) - 1)
    w = pos - lo
    return float(ordered[lo] * (1 - w) + ordered[hi] * w)


def stats(values):
    vals = sorted(values)
    n = len(vals)
    med = float(statistics.median(vals)) if vals else None
    return {"n": n, "median": med, "q1": q(vals, .25), "q3": q(vals, .75),
            "mad": float(statistics.median([abs(v - med) for v in vals])) if vals and med is not None else None}


def score_factor(factor, cur_stats, base_stats, base_scale):
    value = cur_stats["median"]
    center = base_stats["median"]
    direction = factor["direction"]
    anchors = factor["anchors"]
    if direction == "two_sided":
        full_z, zero_z = anchors.get("full_band_z", .5), anchors.get("zero_band_z", 2.0)
        z = abs((value - center) / base_scale)
        raw = 10.0 if z <= full_z else 0.0 if z >= zero_z else 10.0 * (zero_z - z) / (zero_z - full_z)
    elif direction == "higher_is_better":
        full = center + anchors.get("full_z", 1.0) * base_scale
        zero = center + anchors.get("zero_z", -1.5) * base_scale
        raw = (value - zero) / (full - zero) * 10.0
    else:
        full = center - anchors.get("full_z", 1.0) * base_scale
        zero = center + anchors.get("zero_z", 1.5) * base_scale
        raw = (zero - value) / (zero - full) * 10.0
    return round(max(0, min(10, raw)), 2)


def main():
    db = sqlite3.connect(ROOT / "data/phi.db")
    db.row_factory = sqlite3.Row
    run = db.execute("select * from assessment_runs order by id desc limit 1").fetchone()
    end = date.fromisoformat(run["evaluation_date"])
    cur_start = end - timedelta(days=RULES["current_window_days"] - 1)
    base_end = cur_start - timedelta(days=1)
    base_start = base_end - timedelta(days=RULES["baseline_window_days"] - 1)

    def rows(metric):
        field = "value_sum" if metric in SUM_METRICS else "value_mean"
        return db.execute(f"select local_date,{field} as v from daily_metrics where metric=? and {field} is not null order by local_date", (metric,)).fetchall()

    def window(metric, start, stop):
        return [r["v"] for r in rows(metric) if start <= date.fromisoformat(r["local_date"]) <= stop]

    factors_cfg = {f["key"]: f for d in RULES["dimensions"] for f in d["factors"]}
    db_factors = {r["factor_key"]: dict(r) for r in db.execute("select * from factor_assessments where assessment_run_id=?", (run["id"],))}
    res = {"run_id": run["id"], "evaluation_date": run["evaluation_date"], "factor_checks": [], "dimension_checks": [], "mismatches": []}
    recomputed_scores = {}
    for key, factor in factors_cfg.items():
        if factor["method"] not in {"clinical_anchor", "personal_baseline"} or not factor.get("metric"):
            continue
        metric = factor["metric"]
        cur_vals = window(metric, cur_start, end)
        base_vals = window(metric, base_start, base_end)
        if not cur_vals:
            continue
        cs, bs = stats(cur_vals), stats(base_vals)
        if factor["method"] == "clinical_anchor":
            zero, full = factor["anchors"]["zero"], factor["anchors"]["full"]
            score = round(max(0, min(10, (cs["median"] - zero) / (full - zero) * 10)), 2)
        else:
            if bs["n"] < factor["minimum_valid_days"]:
                continue
            scale = max((bs["q3"] - bs["q1"]) / 1.349, bs["mad"] * 1.4826, factor.get("min_scale", 0))
            score = score_factor(factor, cs, bs, scale)
        stored = db_factors[key]
        recomputed_scores[key] = score
        ok = abs(score - stored["score"]) <= 0.02 and abs(cs["median"] - stored["current_value"]) < 1e-4
        entry = {"factor": key, "current_median": round(cs["median"], 4), "baseline_median": round(bs["median"], 4) if bs["median"] is not None else None,
                 "independent_score": score, "stored_score": stored["score"], "stored_rating": stored["rating"], "match": ok}
        res["factor_checks"].append(entry)
        if not ok:
            res["mismatches"].append({"factor": key, "independent": score, "stored": stored["score"]})

    # Independent sleep-regularity: raw sleep segments -> main sleep cluster per night
    sleep_factor = factors_cfg["sleep_regularity"]
    sleep_rows = db.execute(
        "select start_time_utc,end_time_utc,value_text,source_name,device_name,original_tz_offset_minutes "
        "from health_samples where sample_type='HKCategoryTypeIdentifierSleepAnalysis' "
        "and value_text like '%Asleep%'"
    ).fetchall()
    from collections import defaultdict
    from datetime import datetime
    sleep_nights = defaultdict(lambda: defaultdict(list))
    for r in sleep_rows:
        st = datetime.fromisoformat(r["start_time_utc"]); en = datetime.fromisoformat(r["end_time_utc"])
        if (en - st).total_seconds() <= 0:
            continue
        off = r["original_tz_offset_minutes"] or 480
        ls, le = st + timedelta(minutes=off), en + timedelta(minutes=off)
        src = (r["source_name"] or "").lower(); dev = (r["device_name"] or "").lower()
        g = 2 if ("watch" in src or "apple watch" in dev) else (1 if "iphone" in src else 0)
        sleep_nights[le.date()][g].append((ls, le))
    schedule = {}
    for night, groups in sleep_nights.items():
        chosen = next((g for g in (2, 1, 0) if groups.get(g)), None)
        if chosen is None:
            continue
        segs = sorted(groups[chosen]); clusters = [[segs[0]]]
        for seg in segs[1:]:
            if (seg[0] - clusters[-1][-1][1]).total_seconds() <= 180 * 60:
                clusters[-1].append(seg)
            else:
                clusters.append([seg])
        main = max(clusters, key=lambda c: sum((b[1] - b[0]).total_seconds() for b in c))
        if sum((b[1] - b[0]).total_seconds() for b in main) < 3 * 3600:
            continue
        onset = min(b[0] for b in main); wake = max(b[1] for b in main)
        def since18(dt):
            return ((dt.hour * 60 + dt.minute) - 18 * 60) % 1440
        schedule[night] = (since18(onset), since18(wake))
    def sel(a, b):
        return [v for d, v in schedule.items() if a <= d <= b]
    base_night_vals = sel(base_start, base_end); cur_night_vals = sel(cur_start, end)
    base_on = statistics.median([o for o, _w in base_night_vals]); base_wake = statistics.median([w for _o, w in base_night_vals])
    base_devs = [ (abs(o - base_on) + abs(w - base_wake)) / 2 for o, w in base_night_vals]
    cur_devs = [ (abs(o - base_on) + abs(w - base_wake)) / 2 for o, w in cur_night_vals]
    bs = stats(base_devs); cur_med = float(statistics.median(cur_devs))
    scale = max((bs["q3"] - bs["q1"]) / 1.349, bs["mad"] * 1.4826, sleep_factor.get("min_scale", 10))
    # lower-is-better formula from config anchors
    full = bs["median"] - sleep_factor["anchors"]["full_z"] * scale
    zero = bs["median"] + sleep_factor["anchors"]["zero_z"] * scale
    sr_score = round(max(0, min(10, (zero - cur_med) / (zero - full) * 10)), 2)
    sr_stored = db_factors["sleep_regularity"]
    sr_ok = abs(sr_score - sr_stored["score"]) <= 0.02 and abs(cur_med - sr_stored["current_value"]) < 1e-4
    res["factor_checks"].append({"factor": "sleep_regularity", "current_median": round(cur_med, 4),
                                 "baseline_median": round(bs["median"], 4), "independent_score": sr_score,
                                 "stored_score": sr_stored["score"], "match": sr_ok,
                                 "baseline_nights": len(base_night_vals), "current_nights": len(cur_night_vals),
                                 "kind": "raw_sleep_cluster_derived"})
    if not sr_ok:
        res["mismatches"].append({"factor": "sleep_regularity", "independent": sr_score, "stored": sr_stored["score"]})
    recomputed_scores["sleep_regularity"] = sr_score
    # composite equals mean of its recomputed source factors
    for key, factor in factors_cfg.items():
        if factor["method"] == "inferred_composite":
            src = [recomputed_scores.get(s) for s in factor["sources"]]
            if all(v is not None for v in src):
                score = round(sum(src) / len(src), 2)
                recomputed_scores[key] = score
                stored = db_factors[key]
                ok = abs(score - stored["score"]) <= 0.02
                res["factor_checks"].append({"factor": key, "independent_score": score, "stored_score": stored["score"], "match": ok, "kind": "composite_mean"})
                if not ok:
                    res["mismatches"].append({"factor": key, "independent": score, "stored": stored["score"]})
    # dimensions / overall recomputed from independent factor scores and config weights
    weights = {d["key"]: d["weight"] for d in RULES["dimensions"]}
    dim_scores = {}
    for dim in RULES["dimensions"]:
        parts = [(f["weight"], recomputed_scores[f["key"]]) for f in dim["factors"]
                 if f["method"] != "display_only" and f["key"] in recomputed_scores]
        if parts:
            raw = 10.0 * sum(w * s for w, s in parts) / sum(w for w, _s in parts)
            dim_scores[dim["key"]] = round(raw, 2)
    db_dims = {r["dimension_key"]: dict(r) for r in db.execute("select * from dimension_assessments where assessment_run_id=?", (run["id"],))}
    for key, value in dim_scores.items():
        stored = db_dims[key]["score"]
        ok = abs(value - stored) <= 0.02
        res["dimension_checks"].append({"dimension": key, "independent_score": value, "stored_score": stored, "match": ok})
        if not ok:
            res["mismatches"].append({"dimension": key, "independent": value, "stored": stored})
    valid_dims = [d for d in RULES["dimensions"] if dim_scores.get(d["key"]) is not None]
    vw = sum(d["weight"] for d in valid_dims)
    raw_overall = round(sum(dim_scores[d["key"]] * d["weight"] for d in valid_dims) / vw, 2)
    overall = raw_overall if len(valid_dims) >= 2 and vw >= 0.60 else None
    stored_overall = run["overall_score"]
    ok = overall == stored_overall
    res["overall"] = {"independent_score": overall, "stored_score": stored_overall, "valid_dimension_weight": round(vw, 4), "match": ok}
    if not ok:
        res["mismatches"].append({"overall": overall, "stored": stored_overall})
    res["ok"] = not res["mismatches"]
    print(json.dumps(res, ensure_ascii=False, indent=2))
    out = ROOT / "reports/v3/phase-02/replay_independent_results.json"
    out.write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
