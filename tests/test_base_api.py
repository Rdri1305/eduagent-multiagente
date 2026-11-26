"""Pruebas de humo para la aplicación FastAPI base."""

from fastapi.testclient import TestClient

from src.main import app


def test_health_endpoint() -> None:
    with TestClient(app) as client:
        resp = client.get("/api/v1/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["primary_model"] == "gemini-2.5-flash"
    assert data["fallback_model"] == "gemini-2.5-flash-lite"


def test_static_ui_and_docs_served() -> None:
    with TestClient(app) as client:
        index_resp = client.get("/")
        js_resp = client.get("/js/apiClient.js")
        docs_resp = client.get("/docs")

    assert index_resp.status_code == 200
    assert "EduAgent" in index_resp.text
    assert js_resp.status_code == 200
    assert docs_resp.status_code == 200
