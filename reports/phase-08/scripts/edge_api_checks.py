#!/usr/bin/env python3
"""Phase 8 isolated edge-case HTTP checks.

Expected server: an isolated, freshly migrated SQLite DB (all data tables empty),
AI_ENABLED=false, running the real FastAPI app. The script POSTs synthetic files
only, never the real Apple Health export. It prints PASS/FAIL lines and writes a
JSON result.
"""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
import subprocess
import sys
import zipfile
from pathlib import Path

import httpx

MINI_XML = """<?xml version="1.0" encoding="UTF-8"?>
<HealthData locale="zh_CN">
<ExportDate value="2026-12-01 12:00:00 +0800"/>
<Record type="HKQuantityTypeIdentifierHeartRate" sourceName="P8 Test Watch" sourceVersion="1.0" device="&lt;&lt;HKDevice: 0xabc&gt;, name:Apple Watch, manufacturer:Apple Inc., model:Watch, hardware:Watch5,2, software:10.0, creation date:2026-12-01 00:00:00 +0000&gt;" creationDate="2026-12-01 08:00:05 +0800" startDate="2026-12-01 08:00:00 +0800" endDate="2026-12-01 08:01:00 +0800" value="60" unit="count/min"/>
<Record type="HKQuantityTypeIdentifierHeartRate" sourceName="P8 Test Watch" sourceVersion="1.0" device="&lt;&lt;HKDevice: 0xabc&gt;, name:Apple Watch, manufacturer:Apple Inc., model:Watch, hardware:Watch5,2, software:10.0, creation date:2026-12-01 00:00:00 +0000&gt;" creationDate="2026-12-01 08:01:05 +0800" startDate="2026-12-01 08:01:00 +0800" endDate="2026-12-01 08:02:00 +0800" value="62" unit="count/min"/>
<Record type="HKCategoryTypeIdentifierSleepAnalysis" sourceName="P8 Test Watch" sourceVersion="1.0" creationDate="2026-12-01 08:05:00 +0800" startDate="2026-12-01 07:00:00 +0800" endDate="2026-12-01 08:00:00 +0800" value="HKCategoryValueSleepAnalysisAsleepCore"/>
</HealthData>
"""

EMPTY_HEALTH_XML = """<?xml version="1.0" encoding="UTF-8"?>
<HealthData locale="zh_CN"></HealthData>
"""

BROKEN_XML = """<?xml version="1.0" encoding="UTF-8"?>
<HealthData locale="zh_CN"><Record type="HKQuantityTypeIdentifierHeartRate" startDate="2026-12-01 08:00:00 +0800" value="60">
"""


class Checks:
    def __init__(self) -> None:
        self.items: list[dict] = []

    def add(self, name: str, ok: bool, detail) -> None:
        self.items.append({"name": name, "ok": bool(ok), "detail": detail})
        print(("PASS " if ok else "FAIL ") + name + (f" :: {detail}" if detail is not None else ""), flush=True)

    @property
    def failed(self) -> list[dict]:
        return [item for item in self.items if not item["ok"]]


def write_mini_zip(path: Path) -> Path:
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("apple_health_export/export.xml", MINI_XML)
    return path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", required=True)
    parser.add_argument("--db", required=True)
    parser.add_argument("--workdir", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    workdir = Path(args.workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    checks = Checks()
    client = httpx.Client(base_url=args.base, timeout=120.0)
    db = sqlite3.connect(args.db)

    def get_json(path: str, **kwargs):
        response = client.get(path, **kwargs)
        try:
            body = response.json()
        except ValueError:
            body = {"raw": response.text[:300]}
        return response, body

    def post_json(path: str, payload: dict):
        response = client.post(path, json=payload)
        try:
            body = response.json()
        except ValueError:
            body = {"raw": response.text[:300]}
        return response, body

    def upload(name: str, content: bytes, filename: str, content_type: str = "application/zip"):
        return client.post(
            "/api/v1/imports/apple-health",
            files={"file": (filename, content, content_type)},
        )

    def count(table: str) -> int:
        return db.execute(f"select count(*) from {table}").fetchone()[0]

    response, body = get_json("/api/v1/system/health")
    checks.add("health endpoint 200/ok", response.status_code == 200 and body.get("status") == "ok",
               {"status": response.status_code, "body": body})

    response, body = get_json("/api/v1/metrics")
    checks.add("empty DB metrics catalog still returns 24 definitions",
               response.status_code == 200 and body.get("total") == 24
               and all(item["available"] is False for item in body.get("items", [])),
               {"status": response.status_code, "total": body.get("total")})
    response, body = get_json("/api/v1/metrics/heart_rate/series?window=7")
    checks.add("empty DB series gives honest 404 (no fake chart data)",
               response.status_code == 404 and body.get("error", {}).get("code") == "not_found",
               {"status": response.status_code, "error": body.get("error")})
    response, body = get_json("/api/v1/assessments/overview?window=30")
    checks.add("empty DB overview gives honest 404 (no fake assessment)",
               response.status_code == 404, {"status": response.status_code, "error": body.get("error")})
    batches_before = count("import_batches")

    # Unsupported / malformed files.
    response = upload("empty.zip", b"", "empty.zip")
    checks.add("0-byte file rejected 400 invalid_package",
               response.status_code == 400 and response.json().get("error", {}).get("code") == "invalid_package",
               {"status": response.status_code, "error": response.json().get("error")})

    response = upload("not-a-zip.zip", b"not a zip file", "not-a-zip.zip")
    checks.add("non-ZIP bytes rejected 400 invalid_package",
               response.status_code == 400 and response.json().get("error", {}).get("code") == "invalid_package",
               {"status": response.status_code, "error": response.json().get("error")})

    slip_zip = workdir / "zip-slip.zip"
    with zipfile.ZipFile(slip_zip, "w") as archive:
        archive.writestr("../phi-p8-slip-probe.txt", "must not be written")
    escaped_probe = workdir.parent / "phi-p8-slip-probe.txt"
    escaped_probe.unlink(missing_ok=True)
    response = upload("zip_slip.zip", slip_zip.read_bytes(), "zip-slip.zip")
    checks.add("ZIP path traversal rejected 400 and no file escaped",
               response.status_code == 400 and response.json().get("error", {}).get("code") == "invalid_package"
               and not escaped_probe.exists() and not (workdir / "phi-p8-slip-probe.txt").exists(),
               {"status": response.status_code, "error": response.json().get("error")})

    no_xml = workdir / "no-xml.zip"
    with zipfile.ZipFile(no_xml, "w") as archive:
        archive.writestr("apple_health_export/readme.txt", "no HealthData here")
    response = upload("no-xml.zip", no_xml.read_bytes(), "no-xml.zip")
    checks.add("ZIP without HealthData rejected 400 invalid_package",
               response.status_code == 400 and response.json().get("error", {}).get("code") == "invalid_package",
               {"status": response.status_code, "error": response.json().get("error")})

    response = upload("broken.xml", BROKEN_XML.encode("utf-8"), "broken.xml", "application/xml")
    broken_body = response.json()
    broken_error = broken_body.get("error", {})
    broken_batch_id = (broken_error.get("details") or {}).get("batch_id")
    checks.add("malformed XML rejected 422 import_failed with audit batch id",
               response.status_code == 422 and broken_error.get("code") == "import_failed"
               and isinstance(broken_batch_id, int),
               {"status": response.status_code, "error": broken_error})
    if isinstance(broken_batch_id, int):
        row = db.execute(
            "select status,records_inserted,records_seen,error_summary from import_batches where id=?",
            (broken_batch_id,),
        ).fetchone()
        checks.add("failed import batch retained as audit row with error summary",
                   row is not None and row[0] == "failed" and row[1] == 0 and bool(row[3]),
                   {"batch": row})
        leftovers = {
            table: db.execute(f"select count(*) from {table} where import_batch_id=?", (broken_batch_id,)).fetchone()[0]
            for table in ("health_samples", "workouts", "activity_summaries", "source_assets")
        }
        checks.add("failed import cleaned all partial child rows", all(v == 0 for v in leftovers.values()), leftovers)
    checks.add("rejected packages created no import batches except the audited failed XML",
               count("import_batches") == batches_before + (1 if isinstance(broken_batch_id, int) else 0),
               {"import_batches": count("import_batches")})

    # Valid but empty HealthData root.
    response = upload("empty-health.xml", EMPTY_HEALTH_XML.encode("utf-8"), "empty-health.xml", "application/xml")
    empty_body = response.json()
    checks.add("empty HealthData XML completes honestly with 0 records",
               response.status_code == 201 and empty_body.get("status") == "completed"
               and empty_body.get("records_seen") == 0 and empty_body.get("records_inserted") == 0
               and empty_body.get("records_failed") == 0,
               {"status": response.status_code, "batch": {k: empty_body.get(k) for k in
                ("id", "status", "records_seen", "records_inserted", "records_failed", "records_skipped_nested")}})
    response, body = get_json("/api/v1/metrics/heart_rate/series?window=7")
    checks.add("empty import leaves no fabricated series", response.status_code == 404,
               {"status": response.status_code})

    # Valid small ZIP via the real upload endpoint, then same archive again.
    mini_zip = write_mini_zip(workdir / "mini-valid.zip")
    response = upload("mini-valid.zip", mini_zip.read_bytes(), "mini-valid.zip")
    valid_body = response.json()
    checks.add("valid ZIP upload 201 completed (3 samples, 1 XML asset)",
               response.status_code == 201 and valid_body.get("status") == "completed"
               and valid_body.get("records_inserted") == 3 and valid_body.get("records_skipped_duplicate") == 0
               and valid_body.get("summary_json", {}).get("source_assets_inserted") == 1,
               {"status": response.status_code, "batch": {k: valid_body.get(k) for k in
                ("id", "status", "records_seen", "records_inserted", "records_skipped_duplicate",
                 "workouts_inserted", "activity_summaries_inserted")}})
    samples_after_valid = count("health_samples")
    response = upload("mini-valid-again.zip", mini_zip.read_bytes(), "mini-valid-again.zip")
    duplicate_body = response.json()
    checks.add("duplicate valid ZIP: 0 inserted, all duplicate, no pollution",
               response.status_code == 201 and duplicate_body.get("records_inserted") == 0
               and duplicate_body.get("records_skipped_duplicate") == 3
               and duplicate_body.get("workouts_inserted") == 0
               and duplicate_body.get("activity_summaries_inserted") == 0
               and count("health_samples") == samples_after_valid,
               {"status": response.status_code, "batch": {k: duplicate_body.get(k) for k in
                ("id", "status", "records_inserted", "records_skipped_duplicate", "records_inserted")},
                "samples": count("health_samples")})
    response, body = get_json("/api/v1/metrics/heart_rate/series?window=7")
    # Analysis is a separate explicit rebuild step (documented workflow).
    rebuild_env = dict(os.environ)
    db_path = str(Path(args.db).resolve())
    rebuild_env["DATABASE_URL"] = "sqlite:///" + db_path
    rebuild = subprocess.run(
        [sys.executable, "-m", "app.analytics.cli", "rebuild"],
        cwd=str(Path(__file__).resolve().parents[3] / "backend"),
        env=rebuild_env,
        capture_output=True,
        text=True,
        timeout=300,
    )
    rebuild_summary = {}
    try:
        rebuild_summary = json.loads(rebuild.stdout[rebuild.stdout.index("{"):])
    except (ValueError, json.JSONDecodeError):
        pass
    checks.add("analytics rebuild succeeds on tiny imported data (daily + baseline + assessment)",
               rebuild.returncode == 0 and rebuild_summary.get("status") == "completed"
               and rebuild_summary.get("daily_total_rows") == 3
               and rebuild_summary.get("assessment_metric_rows") == 96,
               {"returncode": rebuild.returncode,
                "daily_total_rows": rebuild_summary.get("daily_total_rows"),
                "assessment_total_rows": rebuild_summary.get("assessment_total_rows"),
                "stderr_tail": rebuild.stderr[-300:]})
    response, body = get_json("/api/v1/metrics/heart_rate/series?window=7")
    checks.add("after tiny valid import + rebuild, series has real API point(s)",
               response.status_code == 200 and len(body.get("points", [])) == 1
               and body["points"][0].get("value_mean") == 61.0,
               {"status": response.status_code, "points": body.get("points")})
    response, body = get_json("/api/v1/assessments/overview?window=30")
    checks.add("tiny data overview is honest insufficient_data, no fake stable claim",
               response.status_code == 200 and body.get("overall_trend_label") == "insufficient_data"
               and len(body.get("dimensions", [])) == 5,
               {"status": response.status_code, "overall_trend_label": body.get("overall_trend_label")})

    # AI disabled: clear degradation, no audit row, non-AI still works.
    response, body = get_json("/api/v1/ai/status")
    checks.add("AI status shows disabled and exposes no key field",
               response.status_code == 200 and body.get("enabled") is False
               and body.get("configured") is False and "api_key" not in json.dumps(body).lower(),
               {"enabled": body.get("enabled"), "configured": body.get("configured")})
    insights_before = count("health_insights")
    response, body = post_json("/api/v1/ai/chat", {"question": "测试问题"})
    err = body.get("error", {})
    checks.add("AI disabled chat returns 503 ai_disabled with fallback",
               response.status_code == 503 and err.get("code") == "ai_disabled"
               and bool((err.get("details") or {}).get("fallback")),
               {"status": response.status_code, "error": err})
    response, body = post_json("/api/v1/ai/insights/generate", {"kind": "weekly_summary"})
    err = body.get("error", {})
    checks.add("AI disabled generate returns 503 ai_disabled",
               response.status_code == 503 and err.get("code") == "ai_disabled",
               {"status": response.status_code, "error": err})
    checks.add("AI disabled calls create no health_insights rows", count("health_insights") == insights_before,
               {"before": insights_before, "after": count("health_insights")})
    response, body = get_json("/api/v1/metrics/heart_rate/series?window=7")
    checks.add("non-AI API still works while AI disabled", response.status_code == 200, {"status": response.status_code})

    # Stable error contract / validation codes.
    response, body = get_json("/api/v1/metrics/no_such_metric/series?window=7")
    checks.add("unknown metric -> 404 not_found error object",
               response.status_code == 404 and body.get("error", {}).get("code") == "not_found",
               {"status": response.status_code, "error": body.get("error")})
    response, body = get_json("/api/v1/metrics/heart_rate/trend?window=all")
    checks.add("trend window=all -> 400 (only 7/30/90/365 allowed)",
               response.status_code == 400 and body.get("error", {}).get("code") == "http_error",
               {"status": response.status_code, "error": body.get("error")})
    response, body = get_json("/api/v1/assessments/overview?window=all")
    checks.add("overview invalid window -> 422 validation_error",
               response.status_code == 422 and body.get("error", {}).get("code") == "validation_error",
               {"status": response.status_code, "error": body.get("error")})
    response, body = post_json("/api/v1/ai/chat", {"question": ""})
    checks.add("empty chat question -> 422 validation_error",
               response.status_code == 422 and body.get("error", {}).get("code") == "validation_error",
               {"status": response.status_code, "error": body.get("error")})
    response, body = post_json("/api/v1/ai/chat", {"question": "x", "extra": 1})
    checks.add("extra request field rejected 422", response.status_code == 422,
               {"status": response.status_code})
    response, body = get_json("/api/v1/imports/999999")
    checks.add("missing import batch -> 404 not_found",
               response.status_code == 404 and body.get("error", {}).get("code") == "not_found",
               {"status": response.status_code, "error": body.get("error")})
    response, body = get_json("/api/v1/imports?limit=101")
    checks.add("imports limit over cap -> 422", response.status_code == 422, {"status": response.status_code})
    response, body = get_json("/api/v1/does-not-exist")
    checks.add("unknown route -> 404 error object",
               response.status_code == 404 and body.get("error", {}).get("code") == "not_found",
               {"status": response.status_code, "error": body.get("error")})

    response, body = get_json("/api/v1/imports?limit=100")
    statuses = [item["status"] for item in body.get("items", [])]
    checks.add("imports listing includes completed and failed audited batches",
               response.status_code == 200 and body.get("total") == count("import_batches")
               and "completed" in statuses and "failed" in statuses,
               {"total": body.get("total"), "statuses": statuses})

    db.close()
    result = {
        "ok": not checks.failed,
        "passed": sum(1 for item in checks.items if item["ok"]),
        "failed": checks.failed,
        "checks": checks.items,
    }
    Path(args.out).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"ok": result["ok"], "passed": result["passed"], "failed": len(result["failed"])}, ensure_ascii=False))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
