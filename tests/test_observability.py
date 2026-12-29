import json
import logging
import re

from fastapi.testclient import TestClient

from src.eon.api import create_app
from src.eon.observability import resolve_request_id


def test_request_id_accepts_bounded_safe_values():
    assert resolve_request_id("trace-001") == "trace-001"
    generated = resolve_request_id("invalid/request-id")
    assert re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", generated)


def test_request_id_rejects_oversized_values():
    generated = resolve_request_id("x" * 65)
    assert len(generated) == 32
    assert generated != "x" * 65


def test_response_includes_request_id_and_server_timing(tmp_path):
    client = TestClient(
        create_app(tmp_path / "observations.json", api_token=None, seed_demo_data=False)
    )
    response = client.get(
        "/api/v1/health",
        headers={"X-Request-ID": "eon-trace-2026-001"},
    )

    assert response.status_code == 200
    assert response.headers["X-Request-ID"] == "eon-trace-2026-001"
    assert response.headers["Server-Timing"].startswith("app;dur=")


def test_invalid_request_id_is_replaced_on_response(tmp_path):
    client = TestClient(
        create_app(tmp_path / "observations.json", api_token=None, seed_demo_data=False)
    )
    response = client.get(
        "/api/v1/health",
        headers={"X-Request-ID": "invalid/request"},
    )

    assert response.status_code == 200
    assert response.headers["X-Request-ID"] != "invalid/request"
    assert re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", response.headers["X-Request-ID"])


def test_access_log_is_structured_and_excludes_sensitive_request_data(tmp_path, caplog):
    token = "sensitive-test-token-that-is-not-logged"
    client = TestClient(
        create_app(tmp_path / "observations.json", api_token=token, seed_demo_data=False)
    )
    caplog.set_level(logging.INFO, logger="eon.access")

    response = client.get(
        "/api/v1/health?private_query=must-not-appear",
        headers={
            "X-Request-ID": "eon-log-safe-001",
            "Authorization": f"Bearer {token}",
            "Cookie": "session=private-cookie",
        },
    )

    assert response.status_code == 200
    events = [
        json.loads(record.getMessage())
        for record in caplog.records
        if record.name == "eon.access"
    ]
    assert len(events) == 1
    event = events[0]
    assert event["event"] == "http_request_completed"
    assert event["request_id"] == "eon-log-safe-001"
    assert event["method"] == "GET"
    assert event["path"] == "/api/v1/health"
    assert event["status_code"] == 200
    assert event["duration_ms"] >= 0
    serialized = json.dumps(event)
    assert token not in serialized
    assert "must-not-appear" not in serialized
    assert "private-cookie" not in serialized
