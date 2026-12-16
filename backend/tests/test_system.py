from fastapi.testclient import TestClient

from app.core.config import get_settings


def test_health_returns_service_status(client: TestClient) -> None:
    response = client.get("/api/v1/system/health")

    assert response.status_code == 200
    payload = response.json()
    settings = get_settings()
    assert payload["status"] == "ok"
    assert payload["service"] == settings.app_name
    assert payload["version"] == settings.app_version
    assert payload["environment"] == settings.environment
    assert "time" in payload
