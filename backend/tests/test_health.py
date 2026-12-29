from fastapi.testclient import TestClient

from serviceops_api.main import app

client = TestClient(app)


def test_health_endpoint_returns_service_status() -> None:
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["service"] == "serviceops-api"
    assert payload["environment"] == "development"
    assert "timestamp" in payload

