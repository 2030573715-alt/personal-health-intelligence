from __future__ import annotations

from pathlib import Path

from tests.import_fixtures import make_zip, write_mini_package


def test_upload_list_and_detail(tmp_path: Path, api_client) -> None:
    root = write_mini_package(tmp_path)
    zip_path = make_zip(root, tmp_path / "mini.zip")
    response = api_client.post(
        "/api/v1/imports/apple-health",
        files={"file": ("mini.zip", zip_path.read_bytes(), "application/zip")},
    )
    assert response.status_code == 201, response.text
    payload = response.json()
    assert payload["status"] == "completed"
    assert payload["records_inserted"] == 4
    assert payload["source_kind"] == "zip"
    batch_id = payload["id"]
    assert payload["summary_json"]["analytics_rebuilt"] is True
    assert payload["summary_json"]["analytics_elapsed_seconds"] >= 0

    # Uploading ends with a usable dashboard: derived daily metrics, baselines,
    # assessments and the V3 score snapshot have been rebuilt automatically.
    v3_status = api_client.get("/api/v1/v3/dashboard/current-status")
    assert v3_status.status_code == 200
    assert v3_status.json()["evaluation"]["algorithm_version"] == "3.0.0"

    listing = api_client.get("/api/v1/imports?limit=10&offset=0")
    assert listing.status_code == 200
    body = listing.json()
    assert body["total"] == 1
    assert body["items"][0]["id"] == batch_id

    detail = api_client.get(f"/api/v1/imports/{batch_id}")
    assert detail.status_code == 200
    assert detail.json()["id"] == batch_id
    assert detail.json()["summary_json"]["records_inserted"] == 4

    missing = api_client.get("/api/v1/imports/999999")
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "not_found"


def test_upload_invalid_zip_returns_error(tmp_path: Path, api_client) -> None:
    bad = tmp_path / "bad.zip"
    bad.write_bytes(b"this is not a zip")
    response = api_client.post(
        "/api/v1/imports/apple-health",
        files={"file": ("bad.zip", bad.read_bytes(), "application/zip")},
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_package"


def test_explicit_analytics_rebuild_endpoint(api_client) -> None:
    response = api_client.post("/api/v1/analytics/rebuild")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "completed"
    assert payload["elapsed_seconds"] >= 0
    assert "scoring" in payload
