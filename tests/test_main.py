from fastapi.testclient import TestClient

from src.eon.api import create_app


def test_health_dashboard_and_docs(tmp_path):
    client = TestClient(create_app(tmp_path / "data.json", seed_demo_data=True))
    assert client.get("/").status_code == 200
    assert "EON" in client.get("/").text
    assert client.get("/api/v1/health").json()["status"] == "ok"
    assert client.get("/api/docs").status_code == 200


def test_summary_is_based_on_synthetic_sample(tmp_path):
    client = TestClient(create_app(tmp_path / "data.json", seed_demo_data=True))
    summary = client.get("/api/v1/analytics/summary").json()
    assert summary["observation_count"] == 12
    assert summary["site_count"] == 4
