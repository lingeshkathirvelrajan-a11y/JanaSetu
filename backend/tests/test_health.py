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


def test_dev_docs_and_openapi_enabled(monkeypatch) -> None:
    from app.core.config import get_settings
    from app.main import create_app

    monkeypatch.setenv("APP_ENV", "development")
    get_settings.cache_clear()
    try:
        dev_client = TestClient(create_app())
        assert dev_client.get("/docs").status_code == 200
        assert dev_client.get("/redoc").status_code == 200
        oa = dev_client.get("/openapi.json")
        assert oa.status_code == 200
        assert "/api/v1/health" in oa.json()["paths"]
    finally:
        get_settings.cache_clear()


def test_prod_disables_public_docs_and_keeps_health(monkeypatch) -> None:
    from app.core.config import get_settings
    from app.main import create_app

    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("DEBUG", "false")
    monkeypatch.setenv("DEMO_AUTH_ENABLED", "false")
    monkeypatch.setenv("DATABASE_URL", "sqlite:///:memory:")
    get_settings.cache_clear()
    try:
        prod_app = create_app()
        assert prod_app.docs_url is None
        assert prod_app.redoc_url is None
        assert prod_app.openapi_url is None
        prod_client = TestClient(prod_app)
        assert prod_client.get("/docs").status_code == 404
        assert prod_client.get("/redoc").status_code == 404
        assert prod_client.get("/openapi.json").status_code == 404
        assert prod_client.get("/api/v1/health").status_code == 200
    finally:
        get_settings.cache_clear()


def test_render_yaml_valid_and_includes_ai_settings_without_secrets() -> None:
    from pathlib import Path
    import yaml

    render_path = Path(__file__).resolve().parents[1] / "render.yaml"
    data = yaml.safe_load(render_path.read_text(encoding="utf-8"))
    service = data["services"][0]
    assert service["rootDir"] == "backend"
    assert service["healthCheckPath"] == "/api/v1/health"

    env_map = {entry["key"]: entry for entry in service["envVars"]}
    expected_defaults = {
        "AI_ENABLED": "true",
        "AI_PROVIDER": "gemini",
        "AI_MODEL": "gemini-3.5-flash-lite",
        "AI_REQUEST_TIMEOUT_SECONDS": "15",
        "AI_MAX_OUTPUT_TOKENS": "512",
        "AI_RATE_LIMIT_MAX_REQUESTS": "15",
        "AI_RATE_LIMIT_WINDOW_SECONDS": "60",
    }
    for key, val in expected_defaults.items():
        assert key in env_map
        assert env_map[key]["value"] == val

    assert "GEMINI_API_KEY" in env_map
    assert env_map["GEMINI_API_KEY"].get("sync") is False
    assert "value" not in env_map["GEMINI_API_KEY"]
    # Ensure no duplicate keys
    keys = [entry["key"] for entry in service["envVars"]]
    assert len(keys) == len(set(keys))
