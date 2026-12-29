import json

import pytest

from src.eon.ingestion import decode_import


def test_json_array_and_observations_envelope_are_supported():
    payload = [{"site_id": "SITE-1"}]
    assert decode_import(json.dumps(payload).encode(), "application/json") == payload
    envelope = {"observations": payload}
    assert decode_import(json.dumps(envelope).encode(), "application/json") == payload


def test_geojson_point_maps_longitude_and_latitude_to_observation_fields():
    document = {
        "type": "FeatureCollection",
        "features": [{
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [88.36, 22.57]},
            "properties": {"site_id": "SITE-1"},
        }],
    }

    rows = decode_import(json.dumps(document).encode(), "application/geo+json")

    assert rows == [{"site_id": "SITE-1", "lon": 88.36, "lat": 22.57}]


def test_geojson_null_properties_are_normalized_to_an_empty_object():
    document = {
        "type": "FeatureCollection",
        "features": [{
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [88.36, 22.57]},
            "properties": None,
        }],
    }

    assert decode_import(json.dumps(document).encode(), "application/geo+json") == [
        {"lon": 88.36, "lat": 22.57}
    ]


@pytest.mark.parametrize(
    "geometry",
    [
        {"type": "Polygon", "coordinates": []},
        None,
        "Point",
    ],
)
def test_geojson_rejects_non_point_or_malformed_geometry(geometry):
    document = {
        "type": "FeatureCollection",
        "features": [{"type": "Feature", "geometry": geometry, "properties": {}}],
    }

    with pytest.raises(ValueError, match="Point geometry"):
        decode_import(json.dumps(document).encode(), "application/geo+json")


@pytest.mark.parametrize(
    "coordinates",
    [
        [88.36],
        [88.36, 22.57, 10],
        ["88.36", 22.57],
        [float("nan"), 22.57],
        [True, 22.57],
        [10**400, 22.57],
    ],
)
def test_geojson_rejects_invalid_point_coordinates(coordinates):
    document = {
        "type": "FeatureCollection",
        "features": [{
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": coordinates},
            "properties": {},
        }],
    }

    with pytest.raises((TypeError, ValueError), match="coordinates|Point must"):
        decode_import(json.dumps(document).encode(), "application/geo+json")


def test_geojson_rejects_invalid_features_and_properties():
    bad_feature = {"type": "FeatureCollection", "features": [{"type": "Polygon"}]}
    with pytest.raises(TypeError, match="Feature object"):
        decode_import(json.dumps(bad_feature).encode(), "application/geo+json")

    bad_properties = {
        "type": "FeatureCollection",
        "features": [{
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [88.36, 22.57]},
            "properties": "not-an-object",
        }],
    }
    with pytest.raises(TypeError, match="properties"):
        decode_import(json.dumps(bad_properties).encode(), "application/geo+json")


def test_geojson_requires_a_feature_array():
    document = {"type": "FeatureCollection", "features": {}}
    with pytest.raises(TypeError, match="features must be an array"):
        decode_import(json.dumps(document).encode(), "application/geo+json")


def test_csv_import_rejects_duplicate_or_empty_headers():
    with pytest.raises(ValueError, match="unique"):
        decode_import(b"site_id,site_id\nA,B\n", "text/csv")
    with pytest.raises(ValueError, match="must not be empty"):
        decode_import(b"site_id,\nA,B\n", "text/csv")


def test_csv_import_rejects_rows_with_mismatched_column_counts():
    with pytest.raises(ValueError, match="more values"):
        decode_import(b"site_id,region\nA,South,extra\n", "text/csv")
    with pytest.raises(ValueError, match="fewer values"):
        decode_import(b"site_id,region\nA\n", "text/csv")


def test_csv_import_rejects_missing_headers_and_header_only_documents():
    with pytest.raises(ValueError, match="header row"):
        decode_import(b"", "text/csv")
    with pytest.raises(ValueError, match="between 1 and 5,000"):
        decode_import(b"site_id,region\n", "text/csv")


def test_import_rejects_unsupported_media_types_and_invalid_json():
    with pytest.raises(ValueError, match="Supported formats"):
        decode_import(b"{}", "application/octet-stream")
    with pytest.raises(json.JSONDecodeError):
        decode_import(b"{bad json", "application/json")


def test_import_rejects_non_object_rows_and_excessive_record_counts():
    with pytest.raises(TypeError, match="Every imported record"):
        decode_import(b'["not-an-object"]', "application/json")
    many_rows = json.dumps([{"id": index} for index in range(5001)]).encode()
    with pytest.raises(ValueError, match="between 1 and 5,000"):
        decode_import(many_rows, "application/json")
