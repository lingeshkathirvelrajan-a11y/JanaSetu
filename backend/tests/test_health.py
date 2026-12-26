"""Day 2 baseline tests for FastAPI app startup and health endpoint."""

from fastapi.testclient import TestClient

from app.main import app


def test_root_returns_project_identity() -> None:
    client = TestClient(app)
    response = client.get("/")
    assert response.status_code == 200
    body = response.json()
    assert body["service"] == "JanaSetu API"
    assert body["health"] == "/api/v1/health"


def test_health_endpoint_returns_ok_without_secrets() -> None:
    client = TestClient(app)
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert "integrations" in body
    assert "disclaimer" in body
    # Ensure no sensitive keys leak in health payload
    text = response.text.lower()
    assert "password" not in text
    assert "service_role" not in text
    assert "jwt_secret" not in text


def test_unknown_route_returns_standard_error_envelope() -> None:
    client = TestClient(app)
    response = client.get("/api/v1/does-not-exist")
    assert response.status_code == 404
    body = response.json()
    assert body["error"]["code"] == "NOT_FOUND"
