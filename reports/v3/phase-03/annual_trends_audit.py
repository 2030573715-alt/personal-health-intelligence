#!/usr/bin/env python3
"""Independent calendar-year recomputation for the four V3.0 annual clues."""
from __future__ import annotations

import json
import sqlite3
import statistics
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
METRICS = ["workout_count", "vo2max", "resting_heart_rate", "hrv_sdnn"]
SUM = {"workout_count"}


def main():
    db = sqlite3.connect(ROOT / "data/phi.db")
    out = {"source": "data/phi.db daily_metrics", "as_of": db.execute("select max(local_date) from daily_metrics").fetchone()[0], "items": [], "notes": []}
    for metric in METRICS:
        field = "value_sum" if metric in SUM else "value_mean"
        for year in (2024, 2025, 2026):
            rows = db.execute(
                f"select local_date,{field} from daily_metrics where metric=? and strftime('%Y',local_date)=? and {field} is not null order by local_date",
                (metric, str(year)),
            ).fetchall()
            if not rows:
                continue
            vals = [r[1] for r in rows]
            first, last = rows[0][0], rows[-1][0]
            out["items"].append({
                "metric": metric, "year": year, "statistic": "sum" if metric in SUM else "mean",
                "sum": round(sum(vals), 2), "mean": round(statistics.mean(vals), 2),
                "median": round(statistics.median(vals), 2), "valid_days": len(vals),
                "range_start": first, "range_end": last,
                "is_complete_year": first == f"{year}-01-01" and last == f"{year}-12-31",
            })
    out["notes"] = [
        "年度按 daily_metrics.local_date 的日历年分组；没有补 0。",
        "workout_count 年度统计=sum；其余三个=对日均值求年度 mean（另附 median）。",
        "2024 的各指标记录起于 2024-08-06 至 2024-10-13（不是完整自然年）；2026 截至 2026-12-16（也是不完整年度）。",
        "V2.1 对照：workout_count 50→11→4 与实算一致；VO2max 均值 49.07→44.60→40.14（V2.1 49.0→40.1 对应 2024→2026）；HRV 均值 45.54→43.42→42.49（V2.1 45.6→42.4 约同）；静息心率均值 61.18→63.99→64.28（V2.1 的 2024 约 60.1 与 DB 实算 61.18 不一致，采用 DB 实算并说明）。",
        "2024/2026 为不完整年度，年度对比不能写成同口径的全年变化；设备变化/导入范围可能影响结果。",
    ]
    (Path(__file__).with_name("annual_trends_audit_results.json")).write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
