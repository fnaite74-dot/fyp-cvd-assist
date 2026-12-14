"""System tests. IDs map to the test table in the report."""

from fastapi.testclient import TestClient

from app.main import app


def test_tc_sys_01_health_returns_ok():
    """TC-SYS-01: GET /api/health returns 200 with status ok and database ok."""
    # Using the client as a context manager runs the startup (lifespan) code.
    with TestClient(app) as client:
        response = client.get("/api/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["database"] == "ok"
    assert "version" in body
