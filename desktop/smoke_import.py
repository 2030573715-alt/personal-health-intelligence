"""HTTP smoke test for the packaged desktop app's Apple Health upload path.

Used by the Windows GitHub Actions workflow after it starts PHI.exe.  It
generates 2000 heart-rate records (5000-row chunks would be 95000 bound
parameters; this already exceeds Windows' 32766 SQLite variable limit),
zips them as an Apple Health export, uploads it to the local API and checks
that the import completes.  It needs httpx (already in backend requirements).
"""
from __future__ import annotations

import argparse
import io
import zipfile

import httpx


def make_export_zip(count: int) -> bytes:
    records = []
    for i in range(count):
        day = 1 + (i % 28)
        minute, second = divmod(i, 60)
        stamp = f"2026-11-{day:02d} 08:{minute:02d}:{second:02d} +0800"
        records.append(
            '<Record type="HKQuantityTypeIdentifierHeartRate" sourceName="Smoke Watch" '
            'sourceVersion="1.0" creationDate="2026-12-01 08:00:05 +0800" '
            f'startDate="{stamp}" endDate="{stamp}" value="{60 + (i % 40)}" unit="count/min"/>'
        )
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?><HealthData locale="zh_CN">'
        + "".join(records)
        + "</HealthData>"
    )
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("apple_health_export/export.xml", xml)
    return buffer.getvalue()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--count", type=int, default=2000)
    args = parser.parse_args()

    payload = make_export_zip(args.count)
    response = httpx.post(
        args.base_url.rstrip("/") + "/api/v1/imports/apple-health",
        files={"file": ("smoke.zip", payload, "application/zip")},
        timeout=180,
    )
    print("upload:", response.status_code, response.text[:500])
    response.raise_for_status()
    data = response.json()
    assert data["status"] == "completed", data
    assert data["records_inserted"] == args.count, data
    assert data["records_failed"] == 0, data
    print(f"import ok: {data['records_inserted']} records, status={data['status']}")

    # An upload must end with a usable dashboard: daily metrics, baselines,
    # assessments and the V3 score snapshot are rebuilt automatically.
    status_response = httpx.get(
        args.base_url.rstrip("/") + "/api/v1/v3/dashboard/current-status", timeout=30
    )
    print("v3 current-status:", status_response.status_code, status_response.text[:300])
    status_response.raise_for_status()
    assert status_response.json().get("evaluation"), status_response.json()
    print("auto-rebuild ok: v3 current-status is available")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
