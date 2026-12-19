#!/usr/bin/env python3
"""Check that the local Zhipu API key is not leaked into tracked files/history/logs/DB/API.

Never prints the key itself (only paths/counts). API key is read from local .env.
"""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def read_key(env_path: Path) -> str:
    for line in env_path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if stripped.startswith("ZHIPU_API_KEY="):
            value = stripped.split("=", 1)[1].strip().strip('"').strip("'")
            return value
    return ""


def scan_bytes(blob: bytes, key: bytes) -> bool:
    return key in blob


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--env", default=str(ROOT / ".env"))
    parser.add_argument("--db", default=str(ROOT / "data/phi.db"))
    parser.add_argument("--logs-dir", default="/tmp/phi-phase8/logs")
    parser.add_argument("--base", default="http://127.0.0.1:8000")
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    key = read_key(Path(args.env))
    report = {"key_present_in_env": bool(key), "key_length": len(key), "findings": []}
    if len(key) < 10:
        Path(args.out).write_text(json.dumps({**report, "error": "No usable ZHIPU_API_KEY in env; nothing to scan"}, indent=2))
        print("no usable key in env; skipped value scan")
        return 0
    needle = key.encode("utf-8")

    def flag(path: str) -> None:
        report["findings"].append(path)
        print("FOUND KEY in", path)

    # 1) Working tree files (tracked + untracked) excluding huge/generated/binary/dependency dirs.
    tracked = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT).decode().split("\0")
    scanned = 0
    for rel in tracked:
        if not rel:
            continue
        path = ROOT / rel
        try:
            data = path.read_bytes()
        except OSError:
            continue
        scanned += 1
        if scan_bytes(data, needle):
            flag(rel)
    # Our untracked-to-be-committed reports and docs; ignored runtime artifacts too (reads only).
    extra_roots = [ROOT / "reports", ROOT / "docs", ROOT / "README.md", ROOT / ".env.example",
                   ROOT / "frontend/src", ROOT / "frontend/dist"]
    extra_scanned = 0
    for base in extra_roots:
        files = [base] if base.is_file() else list(base.rglob("*"))
        for path in files:
            if not path.is_file() or path == ROOT / ".env":
                continue
            try:
                data = path.read_bytes()
            except OSError:
                continue
            extra_scanned += 1
            if scan_bytes(data, needle):
                flag(str(path.relative_to(ROOT)))
    report["working_tree_files_scanned"] = scanned
    report["extra_artifact_files_scanned"] = extra_scanned

    # 2) Phase 8 logs (server logs, CLI output, check JSON, etc.)
    logs_dir = Path(args.logs_dir)
    log_files = 0
    if logs_dir.is_dir():
        for path in logs_dir.rglob("*"):
            if not path.is_file():
                continue
            try:
                data = path.read_bytes()
            except OSError:
                continue
            log_files += 1
            if scan_bytes(data, needle):
                flag(str(path))
    report["logs_scanned"] = log_files

    # 3) Git history unified diff text (all commits), streamed to avoid memory spikes.
    proc = subprocess.Popen(["git", "log", "--all", "-p"], cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    history_found = False
    assert proc.stdout is not None
    for chunk in iter(lambda: proc.stdout.read(4 * 1024 * 1024), b""):
        if needle in chunk:
            history_found = True
            break
    proc.stdout.close()
    proc.wait()
    report["git_history_contains_key"] = history_found
    if history_found:
        report["findings"].append("git history")

    # 4) DB text columns that could contain errors/questions/evidence.
    conn = sqlite3.connect(args.db)
    db_checks = [
        ("health_insights", ["text", "error_message", "evidence_json"]),
        ("import_batches", ["error_summary", "summary_json"]),
        ("sync_state", ["last_error"]),
    ]
    db_scanned = 0
    for table, columns in db_checks:
        existing = {row[1] for row in conn.execute(f"pragma table_info({table})")}
        cols = [c for c in columns if c in existing]
        if not cols:
            continue
        where = " or ".join(f"instr({c}, ?) > 0" for c in cols)
        params = [key] * len(cols)
        try:
            match = conn.execute(f"select count(*) from {table} where {where}", params).fetchone()[0]
        except sqlite3.Error:
            match = 0
        db_scanned += 1
        if match:
            flag(f"db:{table}")
    report["db_tables_scanned"] = db_scanned
    report["db_findings"] = None
    # 5) API responses.
    api_paths = ["/api/v1/ai/status", "/api/v1/insights?limit=100", "/api/v1/insights/11", "/api/v1/insights/6", "/api/v1/insights/5"]
    for path in api_paths:
        try:
            body = urllib.request.urlopen(args.base + path, timeout=20).read()
        except Exception as exc:  # network may be intentionally down
            report["findings"].append(f"api check unavailable: {path} ({type(exc).__name__})")
            continue
        if needle in body:
            flag("api:" + path)
    report["api_paths_checked"] = api_paths
    # 6) Git hygiene / ignored files.
    report["env_tracked"] = subprocess.run(["git", "ls-files", "--error-unmatch", ".env"], cwd=ROOT,
                                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0
    report["env_ignored"] = subprocess.run(["git", "check-ignore", "-q", ".env"], cwd=ROOT).returncode == 0
    tracked_sensitive = subprocess.check_output(["git", "ls-files"], cwd=ROOT).decode().splitlines()
    forbidden = [p for p in tracked_sensitive if p == ".env" or p.endswith((".db", ".sqlite", ".sqlite3", ".gpx"))
                 or p.startswith("data/raw/") and not p.endswith(".gitkeep")
                 or p.startswith("data/backups/") or p.startswith("frontend/dist/")]
    report["tracked_sensitive_files"] = forbidden
    if forbidden:
        print("TRACKED SENSITIVE FILES:", forbidden)
    report["ok"] = not report["findings"] and not report["env_tracked"] and report["env_ignored"] and not forbidden
    Path(args.out).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "findings"}, ensure_ascii=False, indent=2))
    print("FINDINGS", report["findings"])
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
