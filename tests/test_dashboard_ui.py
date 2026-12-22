from fastapi.testclient import TestClient
from frontend.dashboard import app


def test_page_does_not_embed_key(monkeypatch):
    monkeypatch.setenv("CSP_API_KEY", "c" * 64)
    with TestClient(app) as client:
        page = client.get("/")
        assert page.status_code == 200
        assert "Ask Saathi" in page.text
        assert "c" * 64 not in page.text
        assert "no-store" in page.headers["cache-control"]


def test_api_still_requires_key(monkeypatch):
    monkeypatch.setenv("CSP_API_KEY", "c" * 64)
    with TestClient(app) as client:
        assert client.get("/dashboard").status_code == 401
        assert client.get("/progress").status_code == 401
        assert client.get("/.env").status_code == 404


def test_page_does_not_replace_api():
    with TestClient(app) as client:
        paths = client.get("/openapi.json").json()["paths"]
        assert "/dashboard" in paths and "/assistant" in paths
        assert "/" not in paths
