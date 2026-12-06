"""Pruebas de humo para la aplicación FastAPI base."""

from fastapi.testclient import TestClient

from src.config import get_settings
from src.main import app


def test_health_endpoint() -> None:
    with TestClient(app) as client:
        resp = client.get("/api/v1/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    settings = get_settings()
    assert data["primary_model"] == settings.primary_model
    assert data["fallback_model"] == settings.fallback_model
    assert data["selected_provider"] in ("auto", "gemini", "groq")
    assert "gemini" in data["providers"] and "groq" in data["providers"]


def test_health_provider_selector_validation(monkeypatch) -> None:
    from src.api import routes_health
    from src.config import Settings

    monkeypatch.setattr(
        routes_health,
        "get_settings",
        lambda: Settings(_env_file=None, gemini_api_key="gem-ok", groq_api_key=""),
    )
    with TestClient(app) as client:
        bad = client.post("/api/v1/health/provider", json={"provider": "groq"})
        assert bad.status_code == 400
        ok = client.post("/api/v1/health/provider", json={"provider": "gemini"})
        assert ok.status_code == 200
        assert ok.json()["selected_provider"] == "gemini"
        reset = client.post("/api/v1/health/provider", json={"provider": "auto"})
        assert reset.status_code == 200


def test_static_ui_and_docs_served() -> None:
    with TestClient(app) as client:
        index_resp = client.get("/")
        js_resp = client.get("/app/apiClient.js")
        docs_resp = client.get("/docs")

    assert index_resp.status_code == 200
    assert "EduAgent" in index_resp.text
    assert js_resp.status_code == 200
    assert js_resp.headers["cache-control"] == "no-cache"
    assert docs_resp.status_code == 200
