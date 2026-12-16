#!/usr/bin/env python3
"""Recompute SHA-256 and sizes for the Phase 0 manifest. Read-only."""
import csv
import hashlib
import os
import time

BASE = "/Users/a1-6/Downloads/apple_health_export"
MANIFEST = os.path.join(os.path.dirname(__file__), "apple_health_export_manifest.csv")

rows = list(csv.DictReader(open(MANIFEST, encoding="utf-8-sig")))
t0 = time.time()
missing, mismatches = [], []
for row in rows:
    path = os.path.join(BASE, row["path"])
    if not os.path.exists(path):
        missing.append(row["path"])
        continue
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(4 * 1024 * 1024), b""):
            digest.update(chunk)
    if digest.hexdigest() != row["sha256"] or os.path.getsize(path) != int(row["size_bytes"]):
        mismatches.append(row["path"])
print(f"manifest_rows={len(rows)}")
print(f"missing={missing}")
print(f"mismatches={mismatches}")
print(f"elapsed_seconds={time.time() - t0:.2f}")
