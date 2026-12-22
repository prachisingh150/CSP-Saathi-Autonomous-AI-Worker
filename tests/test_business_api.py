"""Integration tests for the seeded synthetic database and local API."""
from unittest.mock import patch

import psycopg
import pytest
from fastapi.testclient import TestClient

from api import server


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("CSP_API_KEY", "a" * 64)
    with TestClient(server.app) as client:
        client.headers["X-API-Key"] = "a" * 64
        yield client


@pytest.mark.parametrize("path,key", [
    ("/income", "current_income"), ("/customers", "active_customers"),
    ("/requests", "unresolved_requests"),
])
def test_summaries(client, path, key):
    result = client.get(path)
    assert result.status_code == 200
    assert key in result.json()
    assert "customer_id" not in result.text


def test_goals_and_dashboard(client):
    goals = client.get("/goals").json()
    dashboard = client.get("/dashboard").json()
    assert {g["metric"] for g in goals} == set(dashboard["metrics"])
    assert dashboard["focus"] == "unresolved_requests"
    assert dashboard["business_impact"] == "NOT_MEASURED"


def test_english_default(client):
    with patch("inference.assistant.classify") as model:
        result = client.post("/assistant", json={"question": "What is my income?"})
        model.assert_not_called()
    assert result.status_code == 200
    assert result.json()["topic"] == "monthly_income"
    assert "Monthly income" in result.json()["text"]


def test_local_fallback(client):
    with patch("inference.assistant.classify", side_effect=TimeoutError):
        result = client.post("/assistant", json={"question": "Priority?", "local": True})
    assert result.json()["mode"] == "RULES_FALLBACK"
    assert result.json()["focus"] == "unresolved_requests"


@pytest.mark.parametrize("payload", [
    {"question": "   "}, {"question": "x" * 241},
    {"question": "Income?", "approve": True}, {"question": "Income?", "lang": "xx"},
])
def test_invalid_question(client, payload):
    assert client.post("/assistant", json=payload).status_code == 422


def test_progress(client):
    result = client.get("/progress?scenario=experiment&limit=2")
    assert result.status_code == 200
    rows = result.json()["observations"]
    assert len(rows) <= 2
    assert all("metrics" in r for r in rows)
    assert client.get("/progress?limit=0").status_code == 422
    assert client.get("/progress?scenario=other").status_code == 422


def test_unavailable(client):
    with patch.object(server.tools, "get_income_summary", side_effect=psycopg.OperationalError("PRIVATE")):
        result = client.get("/dashboard")
    assert result.status_code == 503
    assert "PRIVATE" not in result.text
