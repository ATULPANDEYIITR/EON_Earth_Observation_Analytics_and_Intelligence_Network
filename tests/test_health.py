from fastapi.testclient import TestClient

from src.eon.api import create_app
from src.eon.repository import ObservationStore


def test_live_and_legacy_health_endpoints_remain_available(tmp_path):
    client = TestClient(
        create_app(tmp_path / "observations.json", api_token=None, seed_demo_data=False)
    )

    legacy = client.get("/api/v1/health")
    live = client.get("/api/v1/health/live")

    assert legacy.status_code == 200
    assert legacy.json()["status"] == "ok"
    assert live.status_code == 200
    assert live.json()["status"] == "alive"


def test_readiness_reports_readable_file_and_writable_directory(tmp_path):
    store = ObservationStore(tmp_path / "observations.json", seed_data=False)

    checks = store.readiness()

    assert checks == {
        "observation_file_readable": True,
        "storage_directory_writable": True,
    }


def test_readiness_endpoint_returns_200_when_storage_is_usable(tmp_path):
    client = TestClient(
        create_app(tmp_path / "observations.json", api_token=None, seed_demo_data=False)
    )

    response = client.get("/api/v1/health/ready")

    assert response.status_code == 200
    assert response.json()["status"] == "ready"
    assert all(response.json()["checks"].values())


def test_readiness_returns_503_when_observation_file_is_missing(tmp_path):
    app = create_app(tmp_path / "observations.json", api_token=None, seed_demo_data=False)
    app.state.observation_store.path.unlink()
    client = TestClient(app)

    response = client.get("/api/v1/health/ready")

    assert response.status_code == 503
    assert response.json()["status"] == "not_ready"
    assert response.json()["checks"]["observation_file_readable"] is False
    assert "path" not in response.text.casefold()


def test_readiness_returns_503_when_storage_directory_cannot_create_probe_file(
    tmp_path, monkeypatch
):
    store = ObservationStore(tmp_path / "observations.json", seed_data=False)

    def deny_probe(*args, **kwargs):
        raise PermissionError("write access denied")

    monkeypatch.setattr("src.eon.repository.tempfile.TemporaryFile", deny_probe)

    checks = store.readiness()

    assert checks["observation_file_readable"] is True
    assert checks["storage_directory_writable"] is False
