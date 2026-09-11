from fastapi.testclient import TestClient


def test_health_endpoint(client: TestClient):
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert "version" in data


def test_db_health_endpoint(client: TestClient):
    response = client.get("/health/db")
    # Response can be 200 (if DB active) or 503 (if DB auth pending)
    assert response.status_code in (200, 503)
    data = response.json()
    assert "status" in data
    assert "database_reachable" in data
