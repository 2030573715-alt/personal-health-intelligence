#!/usr/bin/env python3
"""Read-only check: Keep vs Apple Watch workouts within 10 minutes.

Uses the exploratory analysis output extras.json (same workspace), not the raw XML.
"""
import datetime
import json

PATH = "/Users/a1-6/Documents/deepseek-harness/default-workspace/apple-health-analysis/extras.json"
workouts = json.load(open(PATH))["workouts"]
keep = [w for w in workouts if w["source"] == "Keep"]
watch = [w for w in workouts if w["source"] != "Keep"]


def parse(value):
    return datetime.datetime.strptime(value[:19], "%Y-%m-%d %H:%M:%S")


overlaps = []
for k in keep:
    for v in watch:
        if v["activity"] != k["activity"]:
            continue
        delta = abs((parse(k["start"]) - parse(v["start"])).total_seconds())
        if delta <= 600:
            overlaps.append((k["start"], k["activity"], v["start"], v["source"]))
print(f"keep={len(keep)} watch_or_other={len(watch)} total={len(workouts)}")
print(f"near_overlaps_within_10min={len(overlaps)}")
for item in overlaps:
    print(item)
