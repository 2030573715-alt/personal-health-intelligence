#!/usr/bin/env python3
"""Read-only check: does the source hash need creationDate?"""
from __future__ import annotations

import hashlib
import json
import re
from lxml import etree

SRC = "/Users/a1-6/Downloads/apple_health_export/导出.xml"
DEVICE_RE = re.compile(
    r"(?:^|,\s*)(name|manufacturer|model|hardware|software):\s*(.*?)"
    r"(?=,\s*(?:name|manufacturer|model|hardware|software|creation date):|>)"
)


def h(payload):
    return hashlib.sha256(
        json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


seen_without = set()
seen_with = set()
n = 0
dup_without = 0
dup_with = 0
for _ev, el in etree.iterparse(SRC, events=("end",), resolve_entities=False, no_network=True, load_dtd=False):
    if el.tag == "Record":
        parent = el.getparent()
        if parent is None or parent.tag != "HealthData":
            continue
        n += 1
        device = dict(DEVICE_RE.findall(el.get("device") or ""))
        sync_id = None
        for child in el:
            if child.tag == "MetadataEntry" and child.get("key") == "HKMetadataKeySyncIdentifier":
                sync_id = child.get("value")
        base = {
            "type": el.get("type"),
            "start": el.get("startDate"),
            "end": el.get("endDate"),
            "value": el.get("value"),
            "unit": el.get("unit"),
            "source": el.get("sourceName"),
            "source_version": el.get("sourceVersion"),
            "device": {"name": device.get("name"), "hardware": device.get("hardware"), "software": device.get("software")},
            "sync_id": sync_id,
        }
        key = h(base)
        key_creation = h({**base, "creation": el.get("creationDate")})
        if key in seen_without:
            dup_without += 1
        else:
            seen_without.add(key)
        if key_creation in seen_with:
            dup_with += 1
        else:
            seen_with.add(key_creation)
        if n % 500000 == 0:
            print("progress", n, flush=True)
    elif el.tag in {"Workout", "ActivitySummary"}:
        parent = el.getparent()
        if parent is not None:
            parent.remove(el)
print("top_level_records", n)
print("unique_without_creationDate", len(seen_without), "duplicates_without_creationDate", dup_without)
print("unique_with_creationDate", len(seen_with), "duplicates_with_creationDate", dup_with)
