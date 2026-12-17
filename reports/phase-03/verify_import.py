#!/usr/bin/env python3
"""Read-only verification of the actual Phase 3 import.

Checks:
- DB counts vs expected Phase 0 counts
- source_assets hashes vs Phase 0 manifest
- event-time/value constraints
- five deterministic random records traced back to the source XML
"""
from __future__ import annotations

import csv
import json
import random
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[2]
BACKEND = PROJECT / "backend"
sys.path.insert(0, str(BACKEND))

from app.importers.apple_health_xml import ParseStats, iter_health_items  # noqa: E402

DB = PROJECT / "data" / "phi.db"
SRC = Path("/Users/a1-6/Downloads/apple_health_export/导出.xml")
MANIFEST = PROJECT / "reports" / "phase-00" / "apple_health_export_manifest.csv"

EXPECTED = {
    "health_samples": 1_950_277,
    "workouts": 65,
    "activity_summaries": 857,
    "source_assets": 55,
}


def main() -> int:
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    failures: list[str] = []

    for table, expected in EXPECTED.items():
        actual = con.execute(f"select count(*) from {table}").fetchone()[0]
        print(f"count {table}: {actual} (expected {expected})")
        if actual != expected:
            failures.append(f"{table} count {actual} != {expected}")

    distinct = con.execute("select count(distinct source_hash) from health_samples").fetchone()[0]
    print(f"distinct_source_hash: {distinct}")
    if distinct != EXPECTED["health_samples"]:
        failures.append("source_hash not unique")

    missing_value = con.execute(
        "select count(*) from health_samples where value_numeric is null and value_text is null"
    ).fetchone()[0]
    print(f"missing_value_rows: {missing_value}")
    if missing_value:
        failures.append("rows missing both numeric and text value")

    type_count = con.execute("select count(distinct sample_type) from health_samples").fetchone()[0]
    print(f"distinct_sample_types: {type_count}")
    if type_count != 42:
        failures.append(f"expected 42 sample types, got {type_count}")

    manifest_hashes = {
        row["sha256"]
        for row in csv.DictReader(MANIFEST.open(encoding="utf-8-sig"))
    }
    asset_hashes = {row[0] for row in con.execute("select file_sha256 from source_assets")}
    print(f"asset_hashes_match_phase0_manifest: {asset_hashes == manifest_hashes}")
    if asset_hashes != manifest_hashes:
        failures.append("source_assets hashes differ from Phase 0 manifest")
    print(
        "source_asset_types:",
        dict(con.execute("select asset_type, count(*) from source_assets group by asset_type").fetchall()),
    )

    print("batch_rows:")
    for row in con.execute(
        "select id,status,records_seen,records_inserted,records_skipped_duplicate,"
        "records_skipped_nested,records_failed,workouts_inserted,activity_summaries_inserted "
        "from import_batches order by id"
    ):
        print(dict(row))

    # Deterministic random selection of five stored rows.
    max_id = con.execute("select max(id) from health_samples").fetchone()[0]
    random.seed(20261217)
    chosen_ids = sorted(random.sample(range(1, max_id + 1), 5))
    placeholders = ",".join("?" for _ in chosen_ids)
    db_rows = con.execute(
        f"select * from health_samples where id in ({placeholders}) order by id", chosen_ids
    ).fetchall()
    targets = {row["source_hash"]: row for row in db_rows}
    print("random_sample_ids:", chosen_ids)
    for row in db_rows:
        print(
            "  DB",
            row["id"],
            row["sample_type"],
            row["local_date"],
            row["value_numeric"],
            row["source_name"],
            row["source_hash"][:12],
        )

    stats = ParseStats()
    found: dict[str, dict] = {}
    for kind, parsed in iter_health_items(SRC, stats):
        if kind == "sample" and parsed["source_hash"] in targets:
            found[parsed["source_hash"]] = parsed
            if len(found) == len(targets):
                break
    print(f"source_xml_matches: {len(found)}/{len(targets)}")

    for source_hash, db_row in targets.items():
        parsed = found.get(source_hash)
        if parsed is None:
            failures.append(f"sample {db_row['id']} not found in source XML")
            continue
        db_start = datetime.fromisoformat(db_row["start_time_utc"]).replace(tzinfo=timezone.utc)
        db_end = datetime.fromisoformat(db_row["end_time_utc"]).replace(tzinfo=timezone.utc)
        db_meta = json.loads(db_row["metadata_json"]) if isinstance(db_row["metadata_json"], str) else db_row["metadata_json"]
        checks = {
            "sample_type": db_row["sample_type"] == parsed["sample_type"],
            "start": db_start == parsed["start_time_utc"],
            "end": db_end == parsed["end_time_utc"],
            "value_numeric": db_row["value_numeric"] == parsed["value_numeric"],
            "value_text": db_row["value_text"] == parsed["value_text"],
            "unit": db_row["unit"] == parsed["unit"],
            "local_date": db_row["local_date"] == str(parsed["local_date"]),
            "source_name": db_row["source_name"] == parsed["source_name"],
            "device_hardware": db_row["device_hardware"] == parsed["device_hardware"],
            "device_software": db_row["device_software"] == parsed["device_software"],
            "source_record_id": db_row["source_record_id"] == parsed["source_record_id"],
            "metadata_json": db_meta == parsed["metadata_json"],
        }
        bad = [key for key, ok in checks.items() if not ok]
        print(f"  trace id={db_row['id']} hash={source_hash[:12]} ok={not bad} bad={bad}")
        if bad:
            failures.append(f"sample {db_row['id']} fields mismatch: {bad}")

    con.close()
    if failures:
        print("FAILURES:", failures)
        return 1
    print("VERIFY_OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
