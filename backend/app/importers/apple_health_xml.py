from __future__ import annotations

import hashlib
import json
import math
import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from lxml import etree

DEVICE_FIELD_RE = re.compile(
    r"(?:^|,\s*)(name|manufacturer|model|hardware|software):\s*(.*?)"
    r"(?=,\s*(?:name|manufacturer|model|hardware|software|creation date):|>)"
)
HEADER_EXPORT_DATE_RE = re.compile(r'<ExportDate\s+value="([^"]*)"')
HEADER_LOCALE_RE = re.compile(r'<HealthData\b[^>]*\blocale="([^"]*)"')
HEADER_EXPORT_VERSION_RE = re.compile(r"HealthKit Export Version:\s*(\d+)")


class RecordParseError(ValueError):
    """A single record cannot be normalized; the importer counts it as failed."""


@dataclass(slots=True)
class ParseStats:
    top_level_records: int = 0
    invalid_records: int = 0
    invalid_workouts: int = 0
    invalid_activity_summaries: int = 0
    invalid_reasons: Counter[str] = field(default_factory=Counter)
    skipped_nested_records: int = 0
    unsupported_top_level: Counter[str] = field(default_factory=Counter)
    record_type_counts: Counter[str] = field(default_factory=Counter)
    source_counts: Counter[str] = field(default_factory=Counter)
    device_hardware_counts: Counter[str] = field(default_factory=Counter)
    workouts: int = 0
    workout_activity_counts: Counter[str] = field(default_factory=Counter)
    activity_summaries: int = 0
    metadata_entries: int = 0
    hrv_beat_records: int = 0
    hrv_beats: int = 0
    export_date: str | None = None
    locale: str | None = None
    export_version: str | None = None

    def as_summary(self) -> dict[str, Any]:
        return {
            "top_level_records": self.top_level_records,
            "invalid_records": self.invalid_records,
            "invalid_workouts": self.invalid_workouts,
            "invalid_activity_summaries": self.invalid_activity_summaries,
            "invalid_reasons": dict(self.invalid_reasons),
            "skipped_nested_records": self.skipped_nested_records,
            "unsupported_top_level": dict(self.unsupported_top_level),
            "record_type_counts": dict(self.record_type_counts),
            "source_counts": dict(self.source_counts),
            "device_hardware_counts": dict(self.device_hardware_counts),
            "workouts": self.workouts,
            "workout_activity_counts": dict(self.workout_activity_counts),
            "activity_summaries": self.activity_summaries,
            "metadata_entries": self.metadata_entries,
            "hrv_beat_records": self.hrv_beat_records,
            "hrv_beats": self.hrv_beats,
            "export_date": self.export_date,
            "locale": self.locale,
            "export_version": self.export_version,
        }


def _text(value: str | None) -> str | None:
    if value is None:
        return None
    value = value.strip()
    return value or None


def parse_apple_datetime(value: str | None) -> tuple[datetime, int | None, date]:
    if not value:
        raise RecordParseError("missing_datetime")
    try:
        local_dt = datetime.strptime(value.strip(), "%Y-%m-%d %H:%M:%S %z")
    except ValueError as exc:
        raise RecordParseError("invalid_datetime") from exc
    offset = local_dt.utcoffset()
    offset_minutes = int(offset.total_seconds() // 60) if offset is not None else None
    utc_dt = local_dt.astimezone(timezone.utc)
    return utc_dt, offset_minutes, local_dt.date()


def parse_device(device: str | None) -> dict[str, str | None]:
    fields = dict(DEVICE_FIELD_RE.findall(device or ""))
    return {
        "name": _text(fields.get("name")),
        "model": _text(fields.get("model")),
        "manufacturer": _text(fields.get("manufacturer")),
        "hardware": _text(fields.get("hardware")),
        "software": _text(fields.get("software")),
    }


def canonical_hash(payload: dict[str, Any]) -> str:
    encoded = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def record_source_hash(record: dict[str, Any], device: dict[str, str | None], creation: str | None) -> str:
    payload = {
        "type": record["sample_type"],
        "start": record["start_raw"],
        "end": record["end_raw"],
        "value": record["value_raw"],
        "unit": record["unit"],
        "source": record["source_name"],
        "source_version": record["source_version"],
        "device": {
            "name": device.get("name"),
            "hardware": device.get("hardware"),
            "software": device.get("software"),
        },
        "creation": creation,
        "sync_id": record.get("source_record_id"),
    }
    return canonical_hash(payload)


def read_export_header(path: Path) -> dict[str, str | None]:
    with path.open("rb") as handle:
        head = handle.read(64 * 1024).decode("utf-8", errors="ignore")
    export_date = HEADER_EXPORT_DATE_RE.search(head)
    locale = HEADER_LOCALE_RE.search(head)
    version = HEADER_EXPORT_VERSION_RE.search(head)
    return {
        "export_date": export_date.group(1) if export_date else None,
        "locale": locale.group(1) if locale else None,
        "export_version": version.group(1) if version else None,
    }


def _parse_record(el, stats: ParseStats) -> dict[str, Any] | None:
    stats.top_level_records += 1
    sample_type = el.get("type")
    if not sample_type:
        stats.invalid_records += 1
        stats.invalid_reasons["missing_type"] += 1
        return None
    stats.record_type_counts[sample_type] += 1
    source_name = el.get("sourceName") or ""
    if source_name:
        stats.source_counts[source_name] += 1

    try:
        start_utc, offset_minutes, local_date = parse_apple_datetime(el.get("startDate"))
        end_utc, _, _ = parse_apple_datetime(el.get("endDate"))
    except RecordParseError as exc:
        stats.invalid_records += 1
        stats.invalid_reasons[str(exc)] += 1
        return None
    if end_utc < start_utc:
        stats.invalid_records += 1
        stats.invalid_reasons["end_before_start"] += 1
        return None

    value_raw = el.get("value")
    if value_raw is None:
        stats.invalid_records += 1
        stats.invalid_reasons["missing_value"] += 1
        return None
    value_numeric: float | None
    value_text: str | None
    try:
        numeric = float(value_raw)
    except ValueError:
        value_numeric = None
        value_text = value_raw
    else:
        if not math.isfinite(numeric):
            stats.invalid_records += 1
            stats.invalid_reasons["non_finite_value"] += 1
            return None
        value_numeric = numeric
        value_text = None

    unit = _text(el.get("unit"))
    device_raw = el.get("device")
    device = parse_device(device_raw)
    device_hardware = device.get("hardware")
    if device_hardware:
        stats.device_hardware_counts[device_hardware] += 1

    metadata: dict[str, Any] = {}
    sync_id: str | None = None
    beats = 0
    for child in el:
        if child.tag == "MetadataEntry":
            key = child.get("key")
            if key:
                metadata[key] = child.get("value")
                stats.metadata_entries += 1
                if key == "HKMetadataKeySyncIdentifier":
                    sync_id = child.get("value")
        elif child.tag == "HeartRateVariabilityMetadataList":
            stats.hrv_beat_records += 1
            beats += sum(1 for item in child if item.tag == "InstantaneousBeatsPerMinute")
    stats.hrv_beats += beats

    creation = el.get("creationDate")
    if creation:
        metadata["_source_creation_date"] = creation
    metadata_json = metadata or None

    record = {
        "sample_type": sample_type,
        "start_raw": el.get("startDate"),
        "end_raw": el.get("endDate"),
        "value_raw": value_raw,
        "unit": unit,
        "source_name": source_name,
        "source_version": el.get("sourceVersion"),
        "source_record_id": sync_id,
    }
    source_hash = record_source_hash(record, device, creation)

    return {
        "sample_type": sample_type,
        "value_numeric": value_numeric,
        "value_text": value_text,
        "unit": unit,
        "original_unit": unit,
        "start_time_utc": start_utc,
        "end_time_utc": end_utc,
        "original_tz_offset_minutes": offset_minutes,
        "local_date": local_date,
        "source_name": source_name,
        "source_version": el.get("sourceVersion"),
        "device_name": device.get("name"),
        "device_hardware": device_hardware,
        "device_software": device.get("software"),
        "source_record_id": sync_id,
        "source_hash": source_hash,
        "metadata_json": metadata_json,
    }


def _unit_conversion(unit: str | None, value: float, target: str) -> float | None:
    unit = (unit or "").strip().lower()
    if target == "km":
        if unit == "km":
            return value
        if unit == "mi":
            return value * 1.609344
        if unit == "m":
            return value / 1000.0
        if unit == "cm":
            return value / 100000.0
        return None
    if target == "kcal":
        if unit == "kcal":
            return value
        if unit == "kj":
            return value / 4.184
        if unit == "cal":
            return value / 1000.0
        return None
    return None


def _parse_workout(el, stats: ParseStats) -> dict[str, Any]:
    stats.workouts += 1
    activity_type = el.get("workoutActivityType") or "UnknownWorkout"
    stats.workout_activity_counts[activity_type] += 1
    start_utc, offset_minutes, local_date = parse_apple_datetime(el.get("startDate"))
    end_utc, _, _ = parse_apple_datetime(el.get("endDate"))

    duration_min: float | None = None
    duration_raw = el.get("duration")
    if duration_raw is not None:
        try:
            duration = float(duration_raw)
            unit = (el.get("durationUnit") or "min").lower()
            duration_min = duration if unit == "min" else duration / 60.0 if unit == "sec" else duration
        except ValueError:
            duration_min = None

    distance_km: float | None = None
    active_energy_kcal: float | None = None
    avg_hr: float | None = None
    max_hr: float | None = None
    distance_total = 0.0
    energy_total = 0.0
    has_distance = False
    has_energy = False
    metadata: dict[str, Any] = {}
    for child in el:
        if child.tag == "MetadataEntry":
            key = child.get("key")
            if key:
                metadata[key] = child.get("value")
                stats.metadata_entries += 1
        elif child.tag == "WorkoutStatistics":
            stat_type = child.get("type")
            try:
                if stat_type == "HKQuantityTypeIdentifierDistanceWalkingRunning":
                    value = float(child.get("sum") or 0)
                    converted = _unit_conversion(child.get("unit"), value, "km")
                    if converted is not None:
                        distance_total += converted
                        has_distance = True
                elif stat_type == "HKQuantityTypeIdentifierActiveEnergyBurned":
                    value = float(child.get("sum") or 0)
                    converted = _unit_conversion(child.get("unit"), value, "kcal")
                    if converted is not None:
                        energy_total += converted
                        has_energy = True
                elif stat_type == "HKQuantityTypeIdentifierHeartRate":
                    avg_value = child.get("average")
                    max_value = child.get("maximum")
                    if avg_value is not None:
                        avg_hr = float(avg_value)
                    if max_value is not None:
                        max_hr = float(max_value)
            except (TypeError, ValueError):
                pass

    if not has_distance:
        raw = el.get("totalDistance")
        if raw is not None:
            try:
                distance_km = _unit_conversion(el.get("totalDistanceUnit"), float(raw), "km")
            except ValueError:
                distance_km = None
    else:
        distance_km = round(distance_total, 6)
    if not has_energy:
        raw = el.get("totalEnergyBurned")
        if raw is not None:
            try:
                active_energy_kcal = _unit_conversion(el.get("totalEnergyBurnedUnit"), float(raw), "kcal")
            except ValueError:
                active_energy_kcal = None
    else:
        active_energy_kcal = round(energy_total, 6)

    creation = el.get("creationDate")
    if creation:
        metadata["_source_creation_date"] = creation
    device = parse_device(el.get("device"))
    source_name = el.get("sourceName") or ""
    payload = {
        "activity_type": activity_type,
        "start": el.get("startDate"),
        "end": el.get("endDate"),
        "duration": el.get("duration"),
        "duration_unit": el.get("durationUnit"),
        "distance_km": distance_km,
        "active_energy_kcal": active_energy_kcal,
        "avg_hr": avg_hr,
        "max_hr": max_hr,
        "source": source_name,
        "source_version": el.get("sourceVersion"),
        "device": {"name": device.get("name"), "hardware": device.get("hardware"), "software": device.get("software")},
        "creation": creation,
    }
    return {
        "workout_activity_type": activity_type,
        "start_time_utc": start_utc,
        "end_time_utc": end_utc,
        "duration_min": duration_min,
        "distance_km": distance_km,
        "active_energy_kcal": active_energy_kcal,
        "avg_heart_rate": avg_hr,
        "max_heart_rate": max_hr,
        "source_name": source_name,
        "source_version": el.get("sourceVersion"),
        "device_name": device.get("name"),
        "device_hardware": device.get("hardware"),
        "device_software": device.get("software"),
        "source_hash": canonical_hash(payload),
        "metadata_json": metadata or None,
    }


def _parse_activity_summary(el, stats: ParseStats) -> dict[str, Any]:
    stats.activity_summaries += 1
    raw = dict(el.attrib)
    try:
        local_date = datetime.strptime(raw["dateComponents"], "%Y-%m-%d").date()
    except (KeyError, ValueError) as exc:
        raise RecordParseError("invalid_activity_summary_date") from exc

    def number(name: str) -> float | None:
        value = raw.get(name)
        if value in (None, ""):
            return None
        try:
            return float(value)
        except ValueError:
            return None

    return {
        "local_date": local_date,
        "active_energy_kcal": number("activeEnergyBurned"),
        "active_energy_goal_kcal": number("activeEnergyBurnedGoal"),
        "exercise_time_min": number("appleExerciseTime"),
        "exercise_goal_min": number("appleExerciseTimeGoal"),
        "stand_hours": number("appleStandHours"),
        "stand_goal_hours": number("appleStandHoursGoal"),
        "move_time_min": number("appleMoveTime"),
        "move_goal_min": number("appleMoveTimeGoal"),
        "source_hash": canonical_hash(raw),
        "metadata_json": None,
    }


def iter_health_items(path: Path, stats: ParseStats) -> Iterator[tuple[str, dict[str, Any]]]:
    """Stream Apple Health XML and yield normalized sample/workout/summary rows.

    Only direct children of HealthData are treated as logical records. Nested
    Record elements (HealthKit repeats them inside Workout) are counted and removed.
    """

    header = read_export_header(path)
    stats.export_date = header["export_date"]
    stats.locale = header["locale"]
    stats.export_version = header["export_version"]

    context = etree.iterparse(
        str(path),
        events=("end",),
        resolve_entities=False,
        no_network=True,
        load_dtd=False,
    )
    for _event, el in context:
        tag = el.tag
        if not isinstance(tag, str):
            continue
        if tag == "Record":
            parent = el.getparent()
            if parent is not None and parent.tag == "HealthData":
                row = _parse_record(el, stats)
                if row is not None:
                    yield "sample", row
            else:
                stats.skipped_nested_records += 1
            if parent is not None:
                parent.remove(el)
        elif tag == "Workout":
            try:
                row = _parse_workout(el, stats)
            except RecordParseError:
                stats.invalid_workouts += 1
                stats.invalid_reasons["invalid_workout"] += 1
            else:
                yield "workout", row
            parent = el.getparent()
            if parent is not None:
                parent.remove(el)
        elif tag == "ActivitySummary":
            try:
                row = _parse_activity_summary(el, stats)
            except RecordParseError:
                stats.invalid_activity_summaries += 1
                stats.invalid_reasons["invalid_activity_summary"] += 1
            else:
                yield "activity_summary", row
            parent = el.getparent()
            if parent is not None:
                parent.remove(el)
        elif tag in {"Correlation", "ClinicalRecord", "Audiogram", "VisionPrescription"}:
            stats.unsupported_top_level[tag] += 1
        elif tag in {"Me", "ExportDate"}:
            el.clear()
