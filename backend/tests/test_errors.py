from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.errors import AppError, register_exception_handlers


def _error_app() -> FastAPI:
    application = FastAPI()
    register_exception_handlers(application)

    @application.get("/app-error")
    def app_error() -> None:
        raise AppError("test_error", "Test error", status_code=400, details={"x": 1})

    @application.get("/validation")
    def validation(item_id: int) -> dict[str, int]:
        return {"item_id": item_id}

    @application.get("/unhandled")
    def unhandled() -> None:
        raise RuntimeError("boom")

    return application


def test_unknown_route_uses_error_shape() -> None:
    application = _error_app()
    with TestClient(application) as client:
        response = client.get("/missing")
        assert response.status_code == 404
        assert response.json()["error"]["code"] == "not_found"


def test_app_error_uses_error_shape() -> None:
    application = _error_app()
    with TestClient(application) as client:
        response = client.get("/app-error")
        assert response.status_code == 400
        body = response.json()
        assert body["error"]["code"] == "test_error"
        assert body["error"]["message"] == "Test error"
        assert body["error"]["details"] == {"x": 1}


def test_validation_error_does_not_echo_input() -> None:
    application = _error_app()
    with TestClient(application) as client:
        response = client.get("/validation?item_id=secret-value")
        assert response.status_code == 422
        body = response.json()
        assert body["error"]["code"] == "validation_error"
        assert body["error"]["details"]
        assert all("input" not in entry for entry in body["error"]["details"])


def test_unhandled_exception_uses_generic_error() -> None:
    application = _error_app()
    with TestClient(application, raise_server_exceptions=False) as client:
        response = client.get("/unhandled")
        assert response.status_code == 500
        body = response.json()
        assert body["error"]["code"] == "internal_error"
        assert body["error"]["message"] == "Internal server error"
        assert "boom" not in response.text
