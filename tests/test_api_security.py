"""Synthetic credentials for isolated tests only."""
import pytest
from fastapi.testclient import TestClient
from api import server

KEY = "b" * 64
ROUTES = ["/dashboard", "/income", "/customers", "/requests", "/goals", "/progress", "/assistant"]


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("CSP_API_KEY", KEY)
    with TestClient(server.app) as test:
        yield test


@pytest.mark.parametrize("route", ROUTES)
def test_missing_key(client, route):
    response = (client.post(route, json={"question": "Income?"}) if route == "/assistant"
                else client.get(route))
    assert response.status_code == 401
    assert KEY not in response.text


def test_wrong_key(client):
    response = client.get("/income", headers={"X-API-Key": "c" * 64})
    assert response.status_code == 401
    assert "c" * 64 not in response.text


def test_duplicate_key(client):
    headers = [("X-API-Key", KEY), ("X-API-Key", KEY)]
    assert client.get("/income", headers=headers).status_code == 401


@pytest.mark.parametrize("value", [None, "short"])
def test_unconfigured(client, monkeypatch, value):
    if value is None:
        monkeypatch.delenv("CSP_API_KEY")
    else:
        monkeypatch.setenv("CSP_API_KEY", value)
    assert client.get("/dashboard", headers={"X-API-Key": KEY}).status_code == 503
    assert client.get("/health").status_code == 200


def test_swagger(client):
    schema = client.get("/openapi.json").json()
    scheme = schema["components"]["securitySchemes"]["CSPKey"]
    assert scheme["in"] == "header" and scheme["name"] == "X-API-Key"
    for route in ROUTES:
        method = "post" if route == "/assistant" else "get"
        assert schema["paths"][route][method]["security"] == [{"CSPKey": []}]
    assert KEY not in str(schema)


def test_valid_key(client, monkeypatch):
    monkeypatch.setattr(server.tools, "get_income_summary", lambda: {"current_income": "17000"})
    response = client.get("/income", headers={"X-API-Key": KEY})
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert response.json() == {"current_income": "17000"}
