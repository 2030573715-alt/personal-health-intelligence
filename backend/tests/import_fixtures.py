from __future__ import annotations

import zipfile
from pathlib import Path

DEVICE = (
    "&lt;&lt;HKDevice: 0xabc&gt;, name:Apple Watch, manufacturer:Apple Inc., "
    "model:Watch, hardware:Watch5,2, software:10.0, "
    "creation date:2026-12-01 00:00:00 +0000&gt;"
)

MINI_XML = f'''<?xml version="1.0" encoding="UTF-8"?>
<HealthData locale="zh_CN">
  <ExportDate value="2026-12-01 12:00:00 +0800"/>
  <Record type="HKQuantityTypeIdentifierHeartRate" sourceName="Test Watch" sourceVersion="1.0"
          device="{DEVICE}" creationDate="2026-12-01 08:00:05 +0800"
          startDate="2026-12-01 08:00:00 +0800" endDate="2026-12-01 08:01:00 +0800"
          value="60" unit="count/min">
    <MetadataEntry key="HKMetadataKeySyncIdentifier" value="SYNC-1"/>
  </Record>
  <Record type="HKCategoryTypeIdentifierSleepAnalysis" sourceName="Test Watch" sourceVersion="1.0"
          creationDate="2026-12-01 08:05:00 +0800" startDate="2026-12-01 07:00:00 +0800"
          endDate="2026-12-01 08:00:00 +0800" value="HKCategoryValueSleepAnalysisAsleepCore"/>
  <Record type="HKQuantityTypeIdentifierHeartRateVariabilitySDNN" sourceName="Test Watch" sourceVersion="1.0"
          creationDate="2026-12-01 08:10:00 +0800" startDate="2026-12-01 08:05:00 +0800"
          endDate="2026-12-01 08:06:00 +0800" value="42.5" unit="ms">
    <HeartRateVariabilityMetadataList>
      <InstantaneousBeatsPerMinute bpm="60" time="08:05:01.00"/>
      <InstantaneousBeatsPerMinute bpm="62" time="08:05:02.00"/>
    </HeartRateVariabilityMetadataList>
    <MetadataEntry key="HKAlgorithmVersion" value="200"/>
  </Record>
  <Record type="HKQuantityTypeIdentifierWorkoutEffortScore" sourceName="Test Watch" sourceVersion="1.0"
          creationDate="2026-12-01 17:31:00 +0800" startDate="2026-12-01 17:30:00 +0800"
          endDate="2026-12-01 17:30:00 +0800" value="5" unit="appleEffortScore"/>
  <Workout workoutActivityType="HKWorkoutActivityTypeRunning" duration="30.0" durationUnit="min"
           sourceName="Test Watch" sourceVersion="1.0" device="{DEVICE}"
           creationDate="2026-12-01 17:35:00 +0800" startDate="2026-12-01 17:00:00 +0800"
           endDate="2026-12-01 17:30:00 +0800">
    <Record type="HKQuantityTypeIdentifierWorkoutEffortScore" sourceName="Test Watch" sourceVersion="1.0"
            creationDate="2026-12-01 17:31:00 +0800" startDate="2026-12-01 17:30:00 +0800"
            endDate="2026-12-01 17:30:00 +0800" value="5" unit="appleEffortScore"/>
    <WorkoutStatistics type="HKQuantityTypeIdentifierDistanceWalkingRunning" sum="5.0" unit="km"/>
    <WorkoutStatistics type="HKQuantityTypeIdentifierActiveEnergyBurned" sum="300" unit="kcal"/>
    <WorkoutStatistics type="HKQuantityTypeIdentifierHeartRate" average="150" maximum="180" unit="count/min"/>
    <MetadataEntry key="HKIndoorWorkout" value="0"/>
  </Workout>
  <ActivitySummary dateComponents="2026-12-01" activeEnergyBurned="500" activeEnergyBurnedGoal="400"
                   activeEnergyBurnedUnit="kcal" appleExerciseTime="45" appleExerciseTimeGoal="30"
                   appleStandHours="10" appleStandHoursGoal="12" appleMoveTime="20" appleMoveTimeGoal="10"/>
</HealthData>
'''


def write_mini_package(root: Path) -> Path:
    root = root / "apple_health_export"
    root.mkdir(parents=True, exist_ok=True)
    (root / "export.xml").write_text(MINI_XML, encoding="utf-8")
    (root / "export_cda.xml").write_text(
        '<?xml version="1.0"?><ClinicalDocument xmlns="urn:hl7-org:v3"><title>Health Data Export</title></ClinicalDocument>',
        encoding="utf-8",
    )
    ecg = root / "electrocardiograms"
    ecg.mkdir()
    (ecg / "ecg_2026-12-01.csv").write_text(
        "姓名,测试\n记录日期,2026-12-01 09:00:00 +0800\n分类,窦性心律\n导联,导联I\n单位,µV\n\n10.5\n20.5\n30.5\n",
        encoding="utf-8",
    )
    routes = root / "workout-routes"
    routes.mkdir()
    (routes / "route_2026-12-01_5.00pm.gpx").write_text(
        '<?xml version="1.0"?><gpx version="1.1" xmlns="http://www.topografix.com/GPX/1/1"><trk><trkseg>'
        '<trkpt lat="23.1" lon="112.8"><ele>10</ele></trkpt>'
        '<trkpt lat="23.2" lon="112.9"><ele>11</ele></trkpt>'
        '</trkseg></trk></gpx>',
        encoding="utf-8",
    )
    return root


def make_zip(package_root: Path, zip_path: Path, *, top_level: str = "apple_health_export") -> Path:
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(package_root.rglob("*")):
            if path.is_file():
                archive.write(path, arcname=str(Path(top_level) / path.relative_to(package_root)))
    return zip_path
