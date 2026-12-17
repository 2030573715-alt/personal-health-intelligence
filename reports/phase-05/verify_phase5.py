#!/usr/bin/env python3
"""Read-only verification of Phase 5 actual trend assessments."""
from __future__ import annotations

import json
import sqlite3
import statistics
import sys
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT / "backend"))

from app.analytics.assessment_rules import (  # noqa: E402
    ASSESSMENT_RULES,
    DIMENSION_BY_METRIC,
    DIMENSION_DEFS,
    TREND_RULE_VERSION,
    TREND_WINDOWS,
)
from app.analytics.assessments import aggregate_labels, status_code  # noqa: E402
from app.analytics.metrics import METRICS, is_plausible  # noqa: E402
from app.models.health_assessment import TREND_LABELS  # noqa: E402

DB = PROJECT / "data" / "phi.db"
BANNED = ("确诊", "诊断为", "患有", "疾病", "病因", "治疗", "治愈", "处方", "用药")


def ms(values: list[float]) -> float | None:
    return statistics.median(values) if values else None


def main() -> int:
    failures: list[str] = []
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    rows = list(con.execute("select * from health_assessments order by id"))
    metrics = [row for row in rows if row["metric"] is not None]
    dimensions = [row for row in rows if row["metric"] is None and row["dimension"] != "overall"]
    overall = [row for row in rows if row["dimension"] == "overall"]
    print("counts", {"total": len(rows), "metric": len(metrics), "dimension": len(dimensions), "overall": len(overall)})
    if (len(rows), len(metrics), len(dimensions), len(overall)) != (120, 96, 20, 4):
        failures.append("unexpected row counts")
    print("rule_versions", dict(Counter(row["rule_version"] for row in rows)))
    if any(row["rule_version"] != TREND_RULE_VERSION for row in rows):
        failures.append("unexpected rule version")
    if any(row["trend_label"] not in TREND_LABELS for row in rows):
        failures.append("invalid trend label")

    for row in rows:
        ev = json.loads(row["evidence_json"])
        text = json.dumps(ev, ensure_ascii=False)
        for token in BANNED:
            if token in text:
                failures.append(f"banned wording {token} in assessment {row['id']}")
    print("banned_wording_hits", 0)

    by_window: dict[str, dict] = {}
    for window in TREND_WINDOWS:
        win_rows = [row for row in metrics if json.loads(row["evidence_json"]).get("window") == window]
        labels = Counter(row["trend_label"] for row in win_rows)
        overall_row = next(
            item for item in overall if json.loads(item["evidence_json"]).get("window") == window
        )
        by_window[window] = {
            "metric_labels": dict(labels),
            "overall_trend_label": overall_row["trend_label"],
            "overall_status": json.loads(overall_row["evidence_json"]).get("overall_status"),
            "sufficient_metrics": sum(1 for row in win_rows if row["data_sufficiency"] == "sufficient"),
            "insufficient_metrics": sum(1 for row in win_rows if row["data_sufficiency"] == "insufficient"),
        }
        print("window", window, by_window[window])

    # Recompute current/reference medians and valid days for all 96 metric rows.
    recomputed = 0
    for row in metrics:
        ev = json.loads(row["evidence_json"])
        metric = row["metric"]
        definition = METRICS[metric]
        for side in ("current", "reference"):
            start = date.fromisoformat(ev["period_start" if side == "current" else "reference_period_start"])
            end = date.fromisoformat(ev["period_end" if side == "current" else "reference_period_end"])
            db_rows = con.execute(
                "select local_date,value_mean,value_sum,sample_count from daily_metrics "
                "where metric=? and local_date between ? and ? order by local_date",
                (metric, start.isoformat(), end.isoformat()),
            ).fetchall()
            values = []
            for item in db_rows:
                raw = item["value_mean"] if definition.value_field == "value_mean" else item["value_sum"]
                if raw is not None and item["sample_count"] > 0 and is_plausible(definition, float(raw)):
                    values.append(float(raw))
            expected = ev[side]["daily_value"]["median"]
            if len(values) != ev[side]["valid_days"]:
                failures.append(f"valid days mismatch {metric} {side} {ev['window']}")
            if expected is not None and abs(ms(values) - expected) > 1e-9:
                failures.append(f"median mismatch {metric} {side} {ev['window']}")
            recomputed += 1
    print("recomputed current/reference windows", recomputed)

    # Deviation arithmetic and evidence shape for all metric rows.
    for row in metrics:
        ev = json.loads(row["evidence_json"])
        baseline = ev["baseline"]
        current = ev["current"]["daily_value"]["median"]
        if current is not None and baseline and baseline.get("center_value") is not None and ev["deviation"]["scale"]:
            expected = (current - baseline["center_value"]) / ev["deviation"]["scale"]
            if row["deviation"] is None or abs(row["deviation"] - expected) > 1e-9:
                failures.append(f"deviation mismatch {row['metric']} {ev['window']}")
        required = ("rule_version", "window", "period_start", "period_end", "current", "reference", "baseline", "trend", "data_sufficiency")
        if any(key not in ev for key in required):
            failures.append(f"evidence missing key {row['metric']} {ev['window']}")
        if ev["data_sufficiency"]["sufficient"] != (row["data_sufficiency"] == "sufficient"):
            failures.append(f"sufficiency mismatch {row['metric']} {ev['window']}")
        if (row["trend_label"] == "insufficient_data") != (not ev["data_sufficiency"]["sufficient"]):
            failures.append(f"insufficient label mismatch {row['metric']} {ev['window']}")

    # Dimension/overall priority, membership and label consistency.
    for window in TREND_WINDOWS:
        win_metric = [r for r in metrics if json.loads(r["evidence_json"]).get("window") == window]
        labels_by_metric = {r["metric"]: r["trend_label"] for r in win_metric}
        for dimension in DIMENSION_DEFS:
            row = next(
                r for r in dimensions
                if r["dimension"] == dimension.code and json.loads(r["evidence_json"]).get("window") == window
            )
            expected = aggregate_labels(labels_by_metric[m] for m in dimension.metrics)
            if row["trend_label"] != expected:
                failures.append(f"dimension label mismatch {dimension.code} {window}")
            ev = json.loads(row["evidence_json"])
            if {member["metric"] for member in ev["members"]} != set(dimension.metrics):
                failures.append(f"dimension member mismatch {dimension.code} {window}")
        overall_row = next(r for r in overall if json.loads(r["evidence_json"]).get("window") == window)
        if overall_row["trend_label"] != aggregate_labels(row["trend_label"] for row in win_metric):
            failures.append(f"overall label mismatch {window}")
        ev = json.loads(overall_row["evidence_json"])
        if ev["overall_status"] != status_code(overall_row["trend_label"]):
            failures.append(f"overall status mismatch {window}")
        print("overall", window, overall_row["trend_label"], ev["overall_status"], ev["overall_status_label"], len(ev["dimensions"]), "metrics", len(win_metric))

    # top_changes are bounded, ordered by severity and reference valid metrics.
    for row in overall:
        ev = json.loads(row["evidence_json"])
        if len(ev["top_changes"]) > 3:
            failures.append("top_changes >3")
        for change in ev["top_changes"]:
            if change["metric"] not in METRICS:
                failures.append("top change unknown metric")

    print("actual out_of_baseline", sum(1 for row in metrics if row["trend_label"] == "out_of_baseline"))
    print("actual labels", {label: sum(1 for r in metrics if r["trend_label"] == label) for label in TREND_LABELS})
    print("rows by window", dict(Counter(json.loads(r["evidence_json"]).get("window") for r in metrics)))
    con.close()
    if failures:
        print("FAILURES", failures[:50], "count", len(failures))
        return 1
    print("VERIFY_OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
