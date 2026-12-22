"""Check the public HTTP contract without requiring a running database."""
from unittest.mock import patch

import psycopg
import pytest
from fastapi.testclient import TestClient

from api import server


@pytest.fixture
def client():
    with TestClient(server.app) as client:
        yield client


def test_health_is_independent(client):
    with patch.object(server, "get_connection") as connect:
        response = client.get("/health")
        connect.assert_not_called()
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "CSP Saathi", "mode": "simulation"}


def test_ready(client):
    with patch.object(server, "get_connection") as connect:
        db = connect.return_value.__enter__.return_value
        db.execute.return_value.fetchone.return_value = (1,)
        response = client.get("/ready")
        db.execute.assert_called_once_with("SELECT 1")
        connect.return_value.__exit__.assert_called_once()
    assert response.status_code == 200
    assert response.json() == {"status": "ready", "database": "connected"}


@pytest.mark.parametrize("error", [ValueError, psycopg.OperationalError])
def test_unavailable(client, error):
    with patch.object(server, "get_connection", side_effect=error("PRIVATE_TEST_VALUE")):
        response = client.get("/ready")
        assert client.get("/health").status_code == 200
    assert response.status_code == 503
    assert response.json() == {"detail": "Database unavailable"}
    assert "PRIVATE_TEST_VALUE" not in response.text


def test_unexpected_database_result(client):
    with patch.object(server, "get_connection") as connect:
        connect.return_value.__enter__.return_value.execute.return_value.fetchone.return_value = None
        assert client.get("/ready").status_code == 503


def test_documentation(client):
    assert client.get("/docs").status_code == 200
    paths = client.get("/openapi.json").json()["paths"]
    assert {"/health", "/ready"} <= paths.keys()
    assert client.post("/ready").status_code == 405
