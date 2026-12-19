#!/usr/bin/env python3
"""Write a deterministic Phase 8 database snapshot (counts + content digests)."""
from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
from pathlib import Path


def digest_rows(conn, sql: str) -> str:
    digest = hashlib.sha256()
    for row in conn.execute(sql):
        digest.update(json.dumps(list(row), ensure_ascii=False, separators=(",", ":")).encode())
        digest.update(b"\n")
    return digest.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    conn = sqlite3.connect(args.db)
    tables = [
        "health_samples", "workouts", "activity_summaries", "source_assets",
        "import_batches", "daily_metrics", "health_baselines", "health_assessments",
        "health_insights", "sync_state",
    ]
    counts = {t: conn.execute(f"select count(*) from {t}").fetchone()[0] for t in tables}
    snapshot = {
        "database": args.db,
        "counts": counts,
        "distinct_source_hash": conn.execute(
            "select count(distinct source_hash) from health_samples"
        ).fetchone()[0],
        "distinct_sample_types": conn.execute(
            "select count(distinct sample_type) from health_samples"
        ).fetchone()[0],
        "distinct_sources": conn.execute(
            "select count(distinct source_name) from health_samples"
        ).fetchone()[0],
        "daily_digest": digest_rows(
            conn,
            "select local_date,metric,value_mean,value_median,value_min,value_max,value_sum,"
            "sample_count,unit,algorithm_version from daily_metrics order by local_date,metric",
        ),
        "baseline_digest": digest_rows(
            conn,
            "select metric,window_start,window_end,window_days,center_value,dispersion_low,"
            "dispersion_high,unit,sample_count,valid_day_count,algorithm_version "
            "from health_baselines order by metric,window_days",
        ),
        "assessment_digest": digest_rows(
            conn,
            "select dimension,metric,period_start,period_end,current_period_value,"
            "reference_period_value,trend_label,deviation,data_sufficiency,rule_version "
            "from health_assessments order by dimension,metric,period_start",
        ),
        "assessment_labels": dict(conn.execute(
            "select trend_label,count(*) from health_assessments where metric is not null group by trend_label"
        ).fetchall()),
        "import_batches": [
            dict(zip(("id", "status", "records_inserted", "records_skipped_duplicate", "records_skipped_nested", "records_failed", "workouts_inserted", "activity_summaries_inserted"), row))
            for row in conn.execute(
                "select id,status,records_inserted,records_skipped_duplicate,records_skipped_nested,"
                "records_failed,workouts_inserted,activity_summaries_inserted from import_batches order by id"
            )
        ],
        "latest_batch_summary": json.loads(
            conn.execute("select summary_json from import_batches order by id desc limit 1").fetchone()[0] or "{}"
        ),
    }
    Path(args.out).write_text(json.dumps(snapshot, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in snapshot.items() if k not in {"latest_batch_summary", "import_batches"}}, ensure_ascii=False, indent=2))
    conn.close()


if __name__ == "__main__":
    main()
