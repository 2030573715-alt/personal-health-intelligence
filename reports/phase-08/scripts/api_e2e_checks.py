#!/usr/bin/env python3
"""Phase 8 HTTP checks against the freshly rebuilt clean-room database.

Reads the real API (the same server the browser uses) and verifies API outputs
against direct SQLite rows for the imported clean-room database. No write calls
are made except HTTP GET. AI generation is exercised by a separate script.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path

import httpx

DIMENSION_MEMBERS = {"heart": 3, "sleep": 6, "fitness": 5, "activity": 4, "vitality": 6}
WINDOWS = ("7", "30", "90", "365")


class Checks:
    def __init__(self) -> None:
        self.items: list[dict] = []

    def add(self, name: str, ok: bool, detail=None) -> None:
        self.items.append({"name": name, "ok": bool(ok), "detail": detail})
        print(("PASS " if ok else "FAIL ") + name + (f" :: {detail}" if detail is not None else ""), flush=True)

    @property
    def failed(self):
        return [item for item in self.items if not item["ok"]]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", required=True)
    parser.add_argument("--db", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    checks = Checks()
    client = httpx.Client(base_url=args.base, timeout=120.0)
    db = sqlite3.connect(args.db)

    def get(path: str):
        response = client.get(path)
        response.raise_for_status()
        return response.json()

    def scalar(sql: str, params=()):
        return db.execute(sql, params).fetchone()[0]

    health = get("/api/v1/system/health")
    checks.add("system health ok", health.get("status") == "ok", {"status": health.get("status")})

    metrics = get("/api/v1/metrics")
    items = metrics.get("items", [])
    checks.add("24 registered metrics", metrics.get("total") == 24 and len(items) == 24,
               {"total": metrics.get("total")})
    checks.add("all 24 metrics available in clean import",
               all(item["available"] for item in items) and sum(item["valid_days"] for item in items) == 14896,
               {"available": sum(1 for item in items if item["available"]),
                "valid_days_sum": sum(item["valid_days"] for item in items)})
    hr = next(item for item in items if item["key"] == "heart_rate")
    checks.add("heart_rate availability matches DB (847 days, latest 2026-12-16)",
               hr["valid_days"] == scalar("select count(*) from daily_metrics where metric='heart_rate'")
               and str(hr["latest_date"]) == "2026-12-16"
               and hr["direction"] == "lower_is_better" and hr["is_core"] is True,
               {"valid_days": hr["valid_days"], "latest_date": hr["latest_date"]})
    checks.add("24 metrics expose direction and minimum_valid_days",
               all(item.get("direction") and len(item.get("minimum_valid_days", {})) == 5 for item in items),
               None)

    # Series: real points, no zero filling, coverage fields, API/DB equality.
    series = get("/api/v1/metrics/heart_rate/series?window=30")
    db_points = db.execute(
        "select local_date,value_mean,value_min,value_max,sample_count from daily_metrics "
        "where metric='heart_rate' and local_date between ? and ? order by local_date",
        (series["start_date"], series["end_date"]),
    ).fetchall()
    api_points = series["points"]
    checks.add("heart_rate 30d series equals DB points",
               len(api_points) == len(db_points) == series["valid_days"]
               and all(str(p["local_date"]) == row[0] and abs(p["value_mean"] - row[1]) < 1e-9
                       and p["sample_count"] == row[4] for p, row in zip(api_points, db_points))
               and series["sufficient"] is True and series["coverage_ratio"] == 1.0,
               {"valid_days": series["valid_days"], "points": len(api_points),
                "date_range": [series["start_date"], series["end_date"]]})

    vo2 = get("/api/v1/metrics/vo2max/series?window=30")
    checks.add("vo2max 30d is honestly insufficient with no zero-filled points",
               vo2["sufficient"] is False and vo2["valid_days"] < 20
               and len(vo2["points"]) == vo2["valid_days"]
               and all(p["value_mean"] is not None for p in vo2["points"])
               and vo2["minimum_valid_days"] == 20,
               {"valid_days": vo2["valid_days"], "minimum": vo2["minimum_valid_days"],
                "sufficient": vo2["sufficient"]})

    all_series = get("/api/v1/metrics/steps/series?window=all")
    checks.add("all-history series starts at real first daily date and matches DB count",
               all_series["start_date"] == "2023-05-29"
               and all_series["valid_days"] == scalar("select count(*) from daily_metrics where metric='steps'")
               and all_series["window"] == "all" and all_series["sufficient"] is True,
               {"start": all_series["start_date"], "valid_days": all_series["valid_days"]})
    clamped = get("/api/v1/metrics/heart_rate/series?window=7&end_date=2026-12-31")
    checks.add("future end_date clamps to latest data, not future empty dates",
               clamped["end_date"] == "2026-12-16" and len(clamped["points"]) == 7,
               {"end_date": clamped["end_date"]})
    missing_metric = client.get("/api/v1/metrics/not_a_metric/series?window=7")
    checks.add("unknown metric 404 does not leak internal error",
               missing_metric.status_code == 404 and "not_found" in missing_metric.text,
               {"status": missing_metric.status_code})

    baselines = get("/api/v1/metrics/heart_rate/baselines")
    window_names = [b["window"] for b in baselines["items"]]
    db_base = db.execute(
        "select center_value,dispersion_low,dispersion_high,valid_day_count from health_baselines "
        "where metric='heart_rate' and window_days=30"
    ).fetchone()
    b30 = next(b for b in baselines["items"] if b["window"] == "30")
    checks.add("heart_rate baselines expose 30/90/365/all and match DB 30d values",
               window_names == ["30", "90", "365", "all"]
               and all(abs((a or 0) - (b or 0)) < 1e-9 for a, b in zip(
                   [b30["center_value"], b30["dispersion_low"], b30["dispersion_high"]], db_base[:3]))
               and b30["valid_day_count"] == db_base[3] and b30["sufficient"] is True,
               {"windows": window_names, "30d": [b30["center_value"], b30["dispersion_low"], b30["dispersion_high"]]})

    # Overview and five dimensions across all four windows.
    overviews = {}
    for window in WINDOWS:
        overview = get(f"/api/v1/assessments/overview?window={window}")
        overviews[window] = overview
        checks.add(f"overview {window}d: 24 metrics, 5 dimensions, period ends 2026-12-16",
                   len(overview.get("dimensions", [])) == 5
                   and len(overview.get("metric_results", [])) == 24
                   and overview.get("period_end") == "2026-12-16"
                   and overview.get("rule_version") == "trend-v1",
                   {"overall_status": overview.get("overall_status"),
                    "overall_trend_label": overview.get("overall_trend_label"),
                    "period_start": overview.get("period_start")})
    for window in WINDOWS:
        db_label = scalar(
            "select trend_label from health_assessments where dimension='overall' and metric is null "
            "and json_extract(evidence_json,'$.window')=?", (window,)
        )
        checks.add(f"overview {window}d overall trend label equals DB",
                   overviews[window]["overall_trend_label"] == db_label,
                   {"api": overviews[window]["overall_trend_label"], "db": db_label})

    for window in WINDOWS:
        for dim, members in DIMENSION_MEMBERS.items():
            detail = get(f"/api/v1/assessments/{dim}?window={window}")
            checks.add(f"dimension {dim} {window}d: {members} members and status present",
                       len(detail.get("members", [])) == members and bool(detail.get("status"))
                       and detail.get("dimension") == dim and len(detail.get("evidence_json", {})) > 0,
                       {"trend_label": detail.get("trend_label"),
                        "data_sufficiency": detail.get("data_sufficiency")})

    overall_detail = get("/api/v1/assessments/overall?window=30")
    checks.add("overall detail returns 24 member assessments",
               len(overall_detail.get("members", [])) == 24
               and overall_detail.get("dimension") == "overall", None)

    trend = get("/api/v1/metrics/heart_rate/trend?window=30")
    overview_30 = overviews["30"]
    overview_hr = next(m for m in overview_30["metric_results"] if m["metric"] == "heart_rate")
    checks.add("metric trend row equals overview row and carries evidence",
               trend["trend_label"] == overview_hr["label"]
               and abs(trend["deviation"] - overview_hr["deviation"]) < 1e-9
               and trend["evidence_json"]["rule_version"] == "trend-v1"
               and len(trend["evidence_json"]["current"]["values"]) == trend["evidence_json"]["current"]["valid_days"],
               {"label": trend["trend_label"], "deviation": trend["deviation"]})
    vo2_trend = get("/api/v1/metrics/vo2max/trend?window=30")
    checks.add("vo2max 30d trend stays insufficient_data (no direction conclusion)",
               vo2_trend["trend_label"] == "insufficient_data"
               and vo2_trend["data_sufficiency"] == "insufficient",
               {"label": vo2_trend["trend_label"]})
    bad_args = client.get("/api/v1/assessments/overview?window=all")
    checks.add("trend window all rejected with structured validation error",
               bad_args.status_code == 422 and bad_args.json()["error"]["code"] == "validation_error",
               {"status": bad_args.status_code})

    # Import batch & DB consistency.
    imports = get("/api/v1/imports?limit=100")
    batch = imports["items"][0]
    checks.add("import API sees exactly the one clean-room ZIP batch",
               imports["total"] == 1 and batch["source_kind"] == "zip"
               and batch["file_name"] == "apple_health_export_p8.zip"
               and batch["status"] == "completed",
               {"total": imports["total"], "id": batch["id"], "file_name": batch["file_name"]})
    checks.add("import batch counts: 1,950,277 inserted, 0 dup/failed, 65 workouts, 857 summaries",
               batch["records_seen"] == 1950277 and batch["records_inserted"] == 1950277
               and batch["records_skipped_duplicate"] == 0 and batch["records_failed"] == 0
               and batch["records_skipped_nested"] == 3
               and batch["workouts_inserted"] == 65
               and batch["activity_summaries_inserted"] == 857,
               {k: batch[k] for k in ("records_seen", "records_inserted", "records_skipped_duplicate",
                                       "records_skipped_nested", "records_failed", "workouts_inserted",
                                       "activity_summaries_inserted")})
    summary = batch.get("summary_json") or {}
    checks.add("batch summary shows 42 types, 9 sources, 55 source assets, 3 skipped nested",
               len(summary.get("record_type_counts", {})) == 42
               and len(summary.get("source_counts", {})) == 9
               and summary.get("source_assets_seen") == 55
               and summary.get("source_assets_inserted") == 55
               and summary.get("skipped_nested_records") == 3
               and summary.get("hrv_beat_records") == 4256 and summary.get("hrv_beats") == 234051,
               {"record_type_counts": len(summary.get("record_type_counts", {})),
                "source_counts": len(summary.get("source_counts", {})),
                "source_assets_seen": summary.get("source_assets_seen")})
    checks.add("DB matches batch totals exactly",
               scalar("select count(*) from health_samples") == 1950277
               and scalar("select count(*) from workouts") == 65
               and scalar("select count(*) from activity_summaries") == 857
               and scalar("select count(*) from source_assets") == 55
               and scalar("select count(*) from daily_metrics") == 14896
               and scalar("select count(*) from health_baselines") == 96
               and scalar("select count(*) from health_assessments") == 120,
               {"health_samples": scalar("select count(*) from health_samples"),
                "daily_metrics": scalar("select count(*) from daily_metrics")})
    asset_types = dict(db.execute("select asset_type,count(*) from source_assets group by asset_type").fetchall())
    checks.add("source asset inventory = 1 healthkit_xml + 1 cda + 11 ecg + 42 gpx",
               asset_types == {"healthkit_xml": 1, "cda_xml": 1, "ecg_csv": 11, "gpx": 42},
               asset_types)

    ai_status = get("/api/v1/ai/status")
    checks.add("AI status has enabled/configured booleans and no credential field",
               isinstance(ai_status.get("enabled"), bool) and isinstance(ai_status.get("configured"), bool)
               and "api_key" not in json.dumps(ai_status).lower(),
               {"enabled": ai_status.get("enabled"), "configured": ai_status.get("configured"),
                "model_id": ai_status.get("model_id")})
    insights = get("/api/v1/insights?limit=100")
    checks.add("insights endpoint is reachable before any new AI use",
               isinstance(insights.get("total"), int), {"total": insights.get("total")})

    db.close()
    result = {"ok": not checks.failed, "passed": sum(1 for i in checks.items if i["ok"]),
              "failed": checks.failed, "checks": checks.items}
    Path(args.out).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"ok": result["ok"], "passed": result["passed"], "failed": len(result["failed"])}, ensure_ascii=False))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
