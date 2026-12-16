#!/usr/bin/env python3
"""Phase 0 read-only Apple Health package validation.

This script only reads the export XML; it does not modify the source package.
It verifies top-level element counts, nested duplicates, date sanity, missing
values, record type coverage, and HRV beat-level metadata.
"""
import sys
import time
from collections import Counter

import lxml.etree as ET

path = sys.argv[1]
t0 = time.time()
top = Counter()
nested = Counter()
record_types = Counter()
missing_value = 0
invalid_dates = 0
min_start = None
max_start = None
record_total = 0
hrv_records = 0
hrv_beats = 0
bad_record_type = 0
depth = 0

context = ET.iterparse(
    path,
    events=("start", "end"),
    resolve_entities=False,
    no_network=True,
    load_dtd=False,
)
for event, el in context:
    if event == "start":
        depth += 1
        if depth == 2:
            top[el.tag] += 1
        if el.tag == "Record" and depth > 2:
            parent = el.getparent()
            nested[parent.tag if parent is not None else "NONE"] += 1
    else:
        if el.tag == "Record":
            record_total += 1
            typ = el.get("type")
            if not typ:
                bad_record_type += 1
            else:
                record_types[typ] += 1
            start = el.get("startDate")
            end = el.get("endDate")
            if not start or not end or start[:19] > end[:19]:
                invalid_dates += 1
            if start:
                if min_start is None or start < min_start:
                    min_start = start
                if max_start is None or start > max_start:
                    max_start = start
            if el.get("value") is None:
                missing_value += 1
            if "HeartRateVariability" in (typ or ""):
                hrv_records += 1
                for child in el:
                    if child.tag == "HeartRateVariabilityMetadataList":
                        hrv_beats += sum(
                            1
                            for x in child
                            if x.tag == "InstantaneousBeatsPerMinute"
                        )
            parent = el.getparent()
            if parent is not None:
                parent.remove(el)
        elif el.tag in ("Workout", "ActivitySummary"):
            parent = el.getparent()
            if parent is not None:
                parent.remove(el)
        depth -= 1

print(f"source={path}")
print(f"elapsed_seconds={time.time() - t0:.2f}")
print("top_level=" + ", ".join(f"{k}:{v}" for k, v in sorted(top.items())))
print(f"record_type_count={len(record_types)}")
print(f"record_total_elements={record_total}")
print(f"records_without_type={bad_record_type}")
print(f"nested_records={dict(nested)}")
print(f"records_missing_value={missing_value}")
print(f"invalid_start_end_dates={invalid_dates}")
print(f"min_start={min_start}")
print(f"max_start={max_start}")
print(f"hrv_records={hrv_records}")
print(f"hrv_beat_samples={hrv_beats}")
print("top_record_types:")
for typ, count in record_types.most_common():
    print(f"  {count}\t{typ}")
