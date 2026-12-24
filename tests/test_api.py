import json

from fastapi.testclient import TestClient

from src.eon.api import create_app

TOKEN = "a" * 32


def record(record_id="import-001"):
    return {
        "id": record_id, "site_id": "IMPORT-01", "site_name": "Imported Wetland",
        "region": "South Asia", "sensor": "Sentinel-2", "acquired_at": "2026-10-15T10:30:00Z",
        "lat": 22.57, "lon": 88.36, "cloud_cover_pct": 8, "blue": .05,
        "red": .1, "nir": .62, "swir1": .24, "source": "API test",
    }


def client(tmp_path, **kwargs):
    return TestClient(create_app(tmp_path / "data.json", api_token=kwargs.get("token", TOKEN),
                                 seed_demo_data=kwargs.get("seed", False),
                                 max_import_bytes=kwargs.get("limit", 1024 * 1024)))


def test_write_authentication(tmp_path):
    api = client(tmp_path)
    assert api.post("/api/v1/observations", json=record()).status_code == 401
    response = api.post("/api/v1/observations", json=record(), headers={"Authorization": f"Bearer {TOKEN}"})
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
    assert response.status_code == 200 and "ndvi" in response.text.splitlines()[0]
    assert api.get("/api/v1/health").headers["x-content-type-options"] == "nosniff"


def test_geojson_import(tmp_path):
    api = client(tmp_path)
    feature = {"type":"FeatureCollection","features":[{"type":"Feature",
        "geometry":{"type":"Point","coordinates":[88.36,22.57]},
        "properties":{k:v for k,v in record("geo-001").items() if k not in {"lat","lon"}}}]}
    response = api.post("/api/v1/observations/import", json=feature,
                        headers={"Authorization":f"Bearer {TOKEN}"})
    assert response.status_code == 201
