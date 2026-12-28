import json

import pytest
from fastapi.testclient import TestClient

from src.eon.api import _csv_safe, create_app

TOKEN = "a" * 32


def record(record_id="import-001"):
    return {
        "id": record_id, "site_id": "IMPORT-01", "site_name": "Imported Wetland",
        "region": "South Asia", "sensor": "Sentinel-2", "acquired_at": "2026-10-15T10:30:00Z",
        "lat": 22.57, "lon": 88.36, "cloud_cover_pct": 8, "blue": .05,
        "red": .1, "nir": .62, "swir1": .24, "source": "API test",
    }


def client(tmp_path, **kwargs):
    return TestClient(create_app(
        tmp_path / "data.json",
        api_token=kwargs.get("token", TOKEN),
        seed_demo_data=kwargs.get("seed", False),
        max_import_bytes=kwargs.get("limit", 1024 * 1024),
    ))


def test_write_authentication(tmp_path):
    api = client(tmp_path)
    assert api.post("/api/v1/observations", json=record()).status_code == 401
    response = api.post(
        "/api/v1/observations", json=record(),
        headers={"Authorization": f"Bearer {TOKEN}"},
    )
    assert response.status_code == 201


def test_json_import_and_duplicate_handling(tmp_path):
    api = client(tmp_path)
    headers = {"Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json"}
    payload = json.dumps([record(), record("import-002")])
    assert api.post("/api/v1/observations/import", content=payload, headers=headers).json()["created"] == 2
    assert api.post("/api/v1/observations/import", content=payload, headers=headers).json()["skipped_duplicates"] == 2


def test_invalid_and_oversized_imports(tmp_path):
    api = client(tmp_path, limit=1024)
    headers = {"Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json"}
    bad = record("bad-001")
    bad["lat"] = 120
    assert api.post("/api/v1/observations/import", json=[bad], headers=headers).status_code == 422
    assert api.post("/api/v1/observations/import", content="x" * 1200, headers=headers).status_code == 413


def test_csv_export_and_security_headers(tmp_path):
    api = client(tmp_path, seed=True)
    response = api.get("/api/v1/export.csv")
    assert response.status_code == 200
    assert "metadata_quality_score" in response.text.splitlines()[0]
    assert api.get("/api/v1/health").headers["x-content-type-options"] == "nosniff"
    docs_policy = api.get("/api/docs").headers["content-security-policy"]
    dashboard_policy = api.get("/").headers["content-security-policy"]
    assert "https://cdn.jsdelivr.net" in docs_policy
    assert "'unsafe-inline'" in docs_policy
    assert "'unsafe-inline'" not in dashboard_policy


def test_csv_export_neutralizes_formula_text(tmp_path):
    api = client(tmp_path)
    payload = record("formula-001")
    payload["site_name"] = " =HYPERLINK(\"https://example.invalid\",\"open\")"
    response = api.post(
        "/api/v1/observations", json=payload,
        headers={"Authorization": f"Bearer {TOKEN}"},
    )
    assert response.status_code == 201
    exported = api.get("/api/v1/export.csv")
    assert "'=HYPERLINK" in exported.text
    assert _csv_safe(" " + chr(9) + "=HYPERLINK") == "'" + " " + chr(9) + "=HYPERLINK"


def test_geojson_import(tmp_path):
    api = client(tmp_path)
    feature = {
        "type": "FeatureCollection",
        "features": [{
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [88.36, 22.57]},
            "properties": {
                key: value for key, value in record("geo-001").items()
                if key not in {"lat", "lon"}
            },
        }],
    }
    response = api.post(
        "/api/v1/observations/import", json=feature,
        headers={"Authorization": f"Bearer {TOKEN}"},
    )
    assert response.status_code == 201


def test_geojson_export_and_quality_endpoint(tmp_path):
    api = client(tmp_path, seed=True)
    export = api.get("/api/v1/export.geojson").json()
    assert export["type"] == "FeatureCollection"
    assert len(export["features"]) == 12
    assert export["features"][0]["geometry"]["type"] == "Point"
    quality = api.get("/api/v1/analytics/quality").json()
    assert quality["observation_count"] == 12
    assert sum(quality["quality_tiers"].values()) == 12


def test_bbox_index_and_quality_filters(tmp_path):
    api = client(tmp_path, seed=True)
    response = api.get(
        "/api/v1/observations",
        params={"bbox": "88,21,90,23", "index": "ndvi", "min_index": .3,
                "max_cloud_cover": 20, "min_quality_score": 80},
    )
    assert response.status_code == 200
    assert response.json()["total"] == 3
    assert all(item["site_id"] == "SUND-01" for item in response.json()["items"])


def test_weekly_ndmi_trend_endpoint(tmp_path):
    api = client(tmp_path, seed=True)
    response = api.get(
        "/api/v1/analytics/trends",
        params={"site_id": "SUND-01", "index": "ndmi", "interval": "weekly"},
    )
    assert response.status_code == 200
    assert len(response.json()) == 3
    assert response.json()[0]["index"] == "NDMI"


def test_bbox_rejects_reversed_bounds(tmp_path):
    api = client(tmp_path, seed=True)
    assert api.get("/api/v1/observations", params={"bbox": "90,23,88,21"}).status_code == 422


def test_production_requires_write_token(tmp_path, monkeypatch):
    monkeypatch.setenv("EON_ENV", "production")
    monkeypatch.delenv("EON_API_TOKEN", raising=False)
    with pytest.raises(ValueError, match="EON_API_TOKEN is required"):
        create_app(tmp_path / "data.json", seed_demo_data=False)



def test_mutating_operations_create_auditable_events(tmp_path):
    api = client(tmp_path)
    headers = {"Authorization": f"Bearer {TOKEN}"}

    assert api.get("/api/v1/audit/events").status_code == 401
    assert api.get("/api/v1/audit/verify").status_code == 401

    created = api.post("/api/v1/observations", json=record("audit-one"), headers=headers)
    assert created.status_code == 201

    imported = api.post(
        "/api/v1/observations/import",
        json=[record("audit-two")],
        headers=headers,
    )
    assert imported.status_code == 201

    deleted = api.delete("/api/v1/observations/audit-one", headers=headers)
    assert deleted.status_code == 204

    events = api.get("/api/v1/audit/events", headers=headers).json()["items"]
    assert [event["action"] for event in events] == [
        "observation.deleted",
        "observation.imported",
        "observation.created",
    ]
    assert all(event["actor"] == "configured-bearer" for event in events)
    assert events[1]["details"] == {
        "created": 1,
        "skipped_duplicates": 0,
        "total_received": 1,
    }
    assert api.get("/api/v1/audit/verify", headers=headers).json()["valid"] is True


def test_audit_events_can_be_filtered_and_paginated(tmp_path):
    api = client(tmp_path)
    headers = {"Authorization": f"Bearer {TOKEN}"}
    api.post("/api/v1/observations", json=record("audit-filter-1"), headers=headers)
    api.post("/api/v1/observations", json=record("audit-filter-2"), headers=headers)

    response = api.get(
        "/api/v1/audit/events",
        params={"action": "observation.created", "limit": 1, "offset": 1},
        headers=headers,
    )
    assert response.status_code == 200
    assert len(response.json()["items"]) == 1
    assert response.json()["items"][0]["resource_id"] == "audit-filter-1"



def test_corrupt_audit_log_blocks_all_observation_mutations(tmp_path):
    api = client(tmp_path)
    headers = {"Authorization": f"Bearer {TOKEN}"}

    existing = api.post(
        "/api/v1/observations",
        json=record("audit-existing"),
        headers=headers,
    )
    assert existing.status_code == 201

    audit_path = tmp_path / "audit.jsonl"
    event = json.loads(audit_path.read_text(encoding="utf-8").splitlines()[0])
    event["resource_id"] = "tampered-resource"
    audit_path.write_text(json.dumps(event) + "\n", encoding="utf-8")

    verification = api.get("/api/v1/audit/verify", headers=headers).json()
    assert verification["valid"] is False

    create_response = api.post(
        "/api/v1/observations",
        json=record("blocked-create"),
        headers=headers,
    )
    assert create_response.status_code == 503
    assert "no observation write was attempted" in create_response.json()["detail"]
    assert api.get("/api/v1/observations/blocked-create").status_code == 404

    import_response = api.post(
        "/api/v1/observations/import",
        json=[record("blocked-import")],
        headers=headers,
    )
    assert import_response.status_code == 503
    assert api.get("/api/v1/observations/blocked-import").status_code == 404

    delete_response = api.delete(
        "/api/v1/observations/audit-existing",
        headers=headers,
    )
    assert delete_response.status_code == 503
    assert api.get("/api/v1/observations/audit-existing").status_code == 200
