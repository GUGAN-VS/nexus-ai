from fastapi.testclient import TestClient

from app.main import app

# TestClient sends requests to the app in memory: no server needs to be running
client = TestClient(app)


def test_health_returns_ok():
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
