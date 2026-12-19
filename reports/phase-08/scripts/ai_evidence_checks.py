#!/usr/bin/env python3
"""Check traceability of successful AI insight audits stored in SQLite.

Reads only local SQLite rows. Does not call a model and does not print API keys.
"""

from __future__ import annotations

import argparse
import json
import re
import sqlite3
import sys
from pathlib import Path

CLAIM_GROUPS = ("observations", "interpretation", "suggestions")
NUMBER_RE = re.compile(r"-?\d{1,3}(?:,\d{3})+(?:\.\d+)?|-?\d+(?:\.\d+)?")
FORBIDDEN_RAW = ("<HealthData", "<?xml", "<trkpt", "latitude", "longitude", "BEGIN PRIVATE KEY")


def numbers_in(obj, out):
    if isinstance(obj, bool):
        return
    if isinstance(obj, (int, float)):
        out.add(float(obj))
    elif isinstance(obj, str):
        for match in NUMBER_RE.findall(obj):
            try:
                out.add(float(match.replace(",", "")))
            except ValueError:
                pass
    elif isinstance(obj, list):
        out.add(float(len(obj)))
        for item in obj:
            numbers_in(item, out)
    elif isinstance(obj, dict):
        out.add(float(len(obj)))
        for item in obj.values():
            numbers_in(item, out)


def allowed_forms(value: float) -> set[float]:
    forms = {float(value), abs(float(value))}
    for digits in (0, 1, 2, 3, 4):
        forms.add(round(float(value), digits))
        forms.add(round(abs(float(value)), digits))
    return forms


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    conn = sqlite3.connect(args.db)
    conn.row_factory = sqlite3.Row
    rows = conn.execute("select * from health_insights where status='success' order by id").fetchall()
    results = []
    failures = []
    for row in rows:
        label = f"insight {row['id']} {row['insight_type']}"
        problems = []
        evidence = json.loads(row["evidence_json"] or "{}")
        answer = evidence.get("structured_answer")
        if not isinstance(answer, dict):
            problems.append("structured_answer missing")
            answer = {}
        if not isinstance(evidence.get("evidence"), dict) or not evidence.get("evidence"):
            problems.append("evidence map missing/empty")
        evidence_map = evidence.get("evidence") or {}
        if not evidence.get("tool_calls"):
            problems.append("tool_calls missing")
        for call in evidence.get("tool_calls") or []:
            evidence_id = call.get("evidence_id")
            if call.get("ok") is True and evidence_id not in evidence_map:
                problems.append(f"tool_call evidence {evidence_id} missing")
        claim_evidence_ids = []
        for group in ("summary",) + CLAIM_GROUPS:
            value = answer.get(group)
            claims = [value] if group == "summary" and isinstance(value, dict) else (value if isinstance(value, list) else [])
            for claim in claims:
                if not isinstance(claim, dict) or not isinstance(claim.get("text"), str):
                    problems.append(f"{group} claim malformed")
                    continue
                ids = claim.get("evidence_ids")
                if not isinstance(ids, list):
                    problems.append(f"{group} evidence_ids not list")
                    continue
                if group != "suggestions" and not ids:
                    problems.append(f"{group} claim has no evidence_ids: {claim.get('text','')[:50]}")
                for evidence_id in ids:
                    claim_evidence_ids.append(evidence_id)
                    if evidence_id not in evidence_map:
                        problems.append(f"{group} references unknown {evidence_id}")
        validation = evidence.get("validation") or {}
        for key in ("output_schema", "numeric_grounding", "safety"):
            if validation.get(key) != "passed":
                problems.append(f"validation.{key} != passed")
        data_gaps = answer.get("data_gaps", [])
        if validation.get("data_gaps_required") and not data_gaps:
            problems.append("data_gaps required but empty")
        if validation.get("data_gaps_present") != bool(data_gaps):
            problems.append("data_gaps_present does not match structured data_gaps")
        if not evidence.get("usage", {}).get("total_tokens"):
            problems.append("usage.total_tokens missing")
        if not evidence.get("provider_request_ids"):
            problems.append("provider_request_ids empty")
        if not evidence.get("finish_reasons"):
            problems.append("finish_reasons empty")
        serialized = json.dumps(evidence, ensure_ascii=False).lower()
        for marker in FORBIDDEN_RAW:
            if marker.lower() in serialized:
                problems.append(f"forbidden raw marker {marker!r} found in evidence")
        # Independent best-effort numeric grounding: every number in claim text
        # should be derivable from its cited evidence (or its rounded form).
        ungrounded = []
        for group in ("summary",) + CLAIM_GROUPS:
            value = answer.get(group)
            claims = [value] if group == "summary" and isinstance(value, dict) else (value if isinstance(value, list) else [])
            for claim in claims:
                if not isinstance(claim, dict):
                    continue
                pool = set()
                for evidence_id in claim.get("evidence_ids", []):
                    if evidence_id in evidence_map:
                        numbers_in(evidence_map[evidence_id], pool)
                allowed = {0.0, 1.0, 2.0, 3.0}
                for number in pool:
                    allowed |= allowed_forms(number)
                for token in NUMBER_RE.findall(claim.get("text", "")):
                    number = float(token.replace(",", ""))
                    if not any(abs(number - allowed_number) < 0.005 for allowed_number in allowed):
                        ungrounded.append(token)
        if ungrounded:
            problems.append(f"numbers not found in cited evidence (best-effort): {ungrounded[:8]}")
        results.append(
            {
                "id": row["id"],
                "insight_type": row["insight_type"],
                "metric": row["metric"],
                "status": row["status"],
                "prompt_version": row["prompt_version"],
                "model_id": row["model_id"],
                "evidence_ids": sorted(evidence_map),
                "tool_calls": [
                    {"name": call.get("name"), "evidence_id": call.get("evidence_id"), "ok": call.get("ok")}
                    for call in evidence.get("tool_calls") or []
                ],
                "claim_evidence_count": len(claim_evidence_ids),
                "validation": validation,
                "data_gap_count": len(data_gaps),
                "usage": evidence.get("usage"),
                "request_id": evidence.get("request_id"),
                "problems": problems,
            }
        )
        for problem in problems:
            failures.append(f"{label}: {problem}")
    result = {"db": args.db, "successful_insights": len(results), "failures": failures, "items": results}
    Path(args.out).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    for item in results:
        print(f"insight {item['id']} {item['insight_type']} {item['metric']}: "
              f"evidence={item['evidence_ids']} claims={item['claim_evidence_count']} "
              f"gaps={item['data_gap_count']} problems={len(item['problems'])}")
    print(json.dumps({"successful_insights": len(results), "failures": failures[:10],
                      "failed": len(failures)}, ensure_ascii=False))
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main())
