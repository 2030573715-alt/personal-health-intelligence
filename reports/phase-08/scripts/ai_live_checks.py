#!/usr/bin/env python3
"""Phase 8 live AI checks, run against the isolated clean-room database.

Three user-triggered operations are attempted once each: health_qa chat,
weekly_summary and metric_trend. On provider failure the API returns a safe
structured 503 with an audit id (and no answer is fabricated); that outcome is
recorded verbatim as a failed attempt, not hidden. No API key is printed.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import httpx


def summarize_detail(detail: dict) -> dict:
    evidence = detail.get("evidence_json") or {}
    answer = evidence.get("structured_answer") or detail.get("structured_answer") or {}
    answer_counts = {
        key: len(answer.get(key) or []) if isinstance(answer.get(key), (list, dict)) else bool(answer.get(key))
        for key in ("summary", "observations", "interpretation", "suggestions", "data_gaps")
    }
    return {
        "id": detail.get("id"),
        "status": detail.get("status"),
        "insight_type": detail.get("insight_type"),
        "metric": detail.get("metric"),
        "prompt_version": detail.get("prompt_version"),
        "model_id": detail.get("model_id"),
        "error_message": detail.get("error_message"),
        "validation": evidence.get("validation"),
        "tool_calls": [
            {"name": call.get("name"), "evidence_id": call.get("evidence_id"), "ok": call.get("ok")}
            for call in (evidence.get("tool_calls") or [])
        ],
        "evidence_ids": sorted((evidence.get("evidence") or {}).keys()),
        "answer_counts": answer_counts,
        "data_gaps": answer.get("data_gaps"),
        "usage": evidence.get("usage"),
        "finish_reasons": evidence.get("finish_reasons"),
        "provider_request_ids": evidence.get("provider_request_ids"),
        "request_id": evidence.get("request_id"),
        "text_excerpt": (detail.get("text") or "")[:300],
        "request_status": evidence.get("request_status"),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--question", default="过去 30 天我的心率和睡眠有什么变化？哪些指标数据不足？")
    args = parser.parse_args()
    client = httpx.Client(base_url=args.base, timeout=httpx.Timeout(300.0, connect=10.0))
    results = {"base": args.base, "attempts": []}

    status = client.get("/api/v1/ai/status")
    results["ai_status"] = status.json()
    before = client.get("/api/v1/insights?limit=1").json().get("total")
    results["insights_before"] = before
    print("AI status:", {k: results["ai_status"].get(k) for k in ("enabled", "configured", "model_id")})

    tasks = [
        ("health_qa", "/api/v1/ai/chat", {"question": args.question}),
        ("weekly_summary", "/api/v1/ai/insights/generate", {"kind": "weekly_summary"}),
        ("metric_trend", "/api/v1/ai/insights/generate", {"kind": "metric_trend", "metric": "heart_rate", "window": "30"}),
    ]
    for name, path, payload in tasks:
        started = time.time()
        entry = {"name": name, "path": path, "payload": payload}
        try:
            response = client.post(path, json=payload)
            entry["http_status"] = response.status_code
            entry["elapsed_seconds"] = round(time.time() - started, 2)
            body = response.json()
            entry["response_keys"] = sorted(body.keys())
            if response.status_code < 300:
                entry["ok"] = True
                if name == "health_qa":
                    entry["insight_id"] = body.get("insight_id")
                    entry["prompt_version"] = body.get("prompt_version")
                    entry["usage"] = body.get("usage")
                    entry["request_id"] = body.get("request_id")
                else:
                    entry["insight_id"] = body.get("id")
                    entry["prompt_version"] = body.get("prompt_version")
                detail_response = client.get(f"/api/v1/insights/{entry['insight_id']}")
                entry["detail_http_status"] = detail_response.status_code
                if detail_response.status_code == 200:
                    entry["detail"] = summarize_detail(detail_response.json())
                else:
                    entry["detail_error"] = detail_response.text[:500]
            else:
                entry["ok"] = False
                error = body.get("error", {})
                entry["error"] = error
                audit_id = (error.get("details") or {}).get("audit_insight_id")
                entry["audit_insight_id"] = audit_id
                if isinstance(audit_id, int):
                    detail_response = client.get(f"/api/v1/insights/{audit_id}")
                    entry["audit_http_status"] = detail_response.status_code
                    if detail_response.status_code == 200:
                        entry["detail"] = summarize_detail(detail_response.json())
            print(name, response.status_code, "elapsed", entry["elapsed_seconds"],
                  "ok", entry["ok"], "error", (entry.get("error") or {}).get("code"))
        except Exception as exc:  # network / timeout / malformed JSON
            entry.update(
                ok=False,
                elapsed_seconds=round(time.time() - started, 2),
                exception=f"{type(exc).__name__}: {str(exc)[:500]}",
            )
            print(name, "EXCEPTION", type(exc).__name__, str(exc)[:200])
        results["attempts"].append(entry)
        if name != "metric_trend":
            time.sleep(2)

    after = client.get("/api/v1/insights?limit=100").json()
    results["insights_after_total"] = after.get("total")
    results["new_insights"] = [
        {"id": item.get("id"), "insight_type": item.get("insight_type"), "status": item.get("status")}
        for item in after.get("items", []) if item.get("id") > (before or 0)
    ]
    results["ok"] = any(a.get("ok") for a in results["attempts"])
    Path(args.out).write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"ok": results["ok"], "insights_before": before,
                      "insights_after_total": results["insights_after_total"],
                      "attempt_results": {a["name"]: a.get("ok") for a in results["attempts"]}},
                     ensure_ascii=False))
    return 0 if results["ok"] else 2


if __name__ == "__main__":
    sys.exit(main())
