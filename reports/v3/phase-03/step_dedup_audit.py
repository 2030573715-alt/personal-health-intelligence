#!/usr/bin/env python3
"""Phase 3 step dedup audit (read-only, deterministic)."""
from __future__ import annotations

import json
import sqlite3
import statistics
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def group(src, dev):
    src = (src or "").lower(); dev = (dev or "").lower()
    if "iwatch" in src or "watch" in src or "apple watch" in dev: return 2
    if "iphone" in src or "iphone" in dev: return 1
    return 0


def pieces(ls, le):
    if le < ls: return
    if le == ls:
        yield ls.replace(second=0, microsecond=0), 1.0; return
    total = (le - ls).total_seconds()
    if total <= 0: return
    cur = ls.replace(second=0, microsecond=0)
    while cur < le:
        nxt = cur + timedelta(minutes=1)
        overlap = (min(le, nxt) - max(ls, cur)).total_seconds()
        if overlap > 0: yield cur, overlap / total
        cur = nxt


def main():
    db = sqlite3.connect(ROOT / "data/phi.db")
    rows = db.execute(
        "select id,start_time_utc,end_time_utc,value_numeric,source_name,device_name,original_tz_offset_minutes "
        "from health_samples where sample_type='HKQuantityTypeIdentifierStepCount'"
    ).fetchall()
    per_min = defaultdict(lambda: defaultdict(lambda: [0.0, set()]))
    skipped = 0
    for rid, st, en, val, src, dev, off in rows:
        if val is None or val < 0: skipped += 1; continue
        off = off if off is not None else 480
        ls = datetime.fromisoformat(st) + timedelta(minutes=off)
        le = datetime.fromisoformat(en) + timedelta(minutes=off)
        g = group(src, dev)
        for m, frac in pieces(ls, le):
            b = per_min[m][g]
            b[0] += float(val) * frac
            b[1].add(rid)
    totals = {"minutes": 0, "both_groups": 0, "same_group_multi": 0, "only_watch": 0, "only_iphone": 0, "only_other": 0}
    per_day = defaultdict(lambda: {"raw": 0.0, "dedup": 0.0, "overlap_minutes": 0, "same_group_multi": 0})
    for m, groups in per_min.items():
        present = [g for g in (0, 1, 2) if g in groups and groups[g][0] > 0]
        totals["minutes"] += 1
        if len(present) > 1:
            totals["both_groups"] += 1; per_day[m.date()]["overlap_minutes"] += 1
        elif present and present[0] == 2: totals["only_watch"] += 1
        elif present and present[0] == 1: totals["only_iphone"] += 1
        elif present: totals["only_other"] += 1
        for g in present:
            if len(groups[g][1]) > 1:
                totals["same_group_multi"] += 1
                per_day[m.date()]["same_group_multi"] += 1
        chosen = max(groups)
        ded = groups[chosen][0]
        per_day[m.date()]["raw"] += sum(v[0] for v in groups.values())
        per_day[m.date()]["dedup"] += ded
    db_dedup = dict(db.execute("select local_date,value_sum from daily_metrics where metric='steps'").fetchall())
    db_by_date = {date.fromisoformat(k): v for k, v in db_dedup.items()}
    mismatches = {d.isoformat(): [round(per_day[d]["dedup"], 3), db_by_date.get(d)] for d in per_day if abs(per_day[d]["dedup"] - (db_by_date.get(d) or 0)) > 0.01}
    vals = sorted(db_dedup.values())
    raw_total = sum(v["raw"] for v in per_day.values()); dedup_total = sum(v["dedup"] for v in per_day.values())
    summary = {
        "step_rows": len(rows), "skipped_invalid": skipped,
        "step_minutes": totals["minutes"], "overlap_minutes_between_source_groups": totals["both_groups"],
        "same_group_multi_record_minutes": totals["same_group_multi"],
        "only_watch_minutes": totals["only_watch"], "only_iphone_minutes": totals["only_iphone"], "only_other_minutes": totals["only_other"],
        "raw_total_value": round(raw_total, 2), "dedup_total_value": round(dedup_total, 2),
        "difference_total": round(raw_total - dedup_total, 2),
        "difference_pct": round((1 - dedup_total / raw_total) * 100, 2),
        "dedup_daily_mean": round(statistics.mean(vals), 1), "dedup_daily_median": round(statistics.median(vals), 1),
        "dedup_days": len(vals),
        "dedup_mismatch_days_vs_daily_metrics": mismatches,
        "max_overlap_day": max(((d.isoformat(), v["overlap_minutes"]) for d, v in per_day.items()), key=lambda x: x[1]),
        "sample_2026_12_16": {k: (round(v, 3) if isinstance(v, float) else v) for k, v in per_day[date(2026,12,16)].items()},
        "sample_2024_10_20": {k: (round(v, 3) if isinstance(v, float) else v) for k, v in per_day[date(2024,10,20)].items()},
        "note": "raw=all groups summed by minute assignment; dedup=minute-highest-priority-present-group total; same-group multi-record minutes remain a review flag (no deletion).",
    }
    out = Path(__file__).with_name("step_dedup_audit_results.json")
    out.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
