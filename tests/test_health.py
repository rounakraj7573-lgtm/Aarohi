from fastapi.testclient import TestClient
from app import app
import turso_cache

client = TestClient(app)


def test_health_endpoint():
    response = client.get("/api/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"  # Process liveness, not a database guarantee.
    assert data["app"] == "Aarohi AI"
    assert "model_configured" in data
    assert data["storage_status"] in {"connected", "unavailable", "not_configured"}


def test_health_reports_unavailable_turso_separately(monkeypatch):
    monkeypatch.setenv("TURSO_DATABASE_URL", "libsql://health-test.turso.io")
    monkeypatch.setenv("TURSO_AUTH_TOKEN", "test-token")
    monkeypatch.setattr(turso_cache, "check_turso_connection", lambda: False)

    response = client.get("/api/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["workspace_storage"] == "turso_configured"
    assert data["workspace_connection"] == "unavailable"
    assert data["storage_status"] == "unavailable"


def test_health_reports_connected_turso(monkeypatch):
    monkeypatch.setenv("TURSO_DATABASE_URL", "libsql://health-test.turso.io")
    monkeypatch.setenv("TURSO_AUTH_TOKEN", "test-token")
    monkeypatch.setattr(turso_cache, "check_turso_connection", lambda: True)

    response = client.get("/api/health")
    assert response.status_code == 200
    data = response.json()
    assert data["workspace_connection"] == "connected"
    assert data["storage_status"] == "connected"


def test_homepage_serves_html():
    response = client.get("/")
    assert response.status_code == 200
    assert "Aarohi AI" in response.text
