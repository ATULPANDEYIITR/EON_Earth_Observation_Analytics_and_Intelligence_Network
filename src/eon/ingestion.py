"""Strict decoders for the supported EON observation import formats."""

from __future__ import annotations

import csv
import io
import json
import math
from typing import Any

SUPPORTED_JSON_MEDIA_TYPES = {
    "application/json",
    "application/geo+json",
    "application/vnd.geo+json",
    "",
}
SUPPORTED_CSV_MEDIA_TYPES = {"text/csv", "application/csv"}
MAX_IMPORT_RECORDS = 5_000


def _validate_records(rows: list[Any]) -> list[dict[str, Any]]:
    if not rows or len(rows) > MAX_IMPORT_RECORDS:
        raise ValueError("Import must contain between 1 and 5,000 records")
    if any(not isinstance(row, dict) for row in rows):
        raise TypeError("Every imported record must be an object")
    return rows


def _decode_csv(raw: bytes) -> list[dict[str, Any]]:
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
    headers = reader.fieldnames
    if not headers:
        raise ValueError("CSV must contain a header row")
    normalized_headers = [header.strip().casefold() for header in headers]
    if any(not header for header in normalized_headers):
        raise ValueError("CSV headers must not be empty")
    if len(set(normalized_headers)) != len(normalized_headers):
        raise ValueError("CSV headers must be unique")
    rows: list[dict[str, Any]] = []
    for line_number, row in enumerate(reader, start=2):
        if None in row:
            raise ValueError(f"CSV row {line_number} contains more values than its header")
        if any(value is None for value in row.values()):
            raise ValueError(f"CSV row {line_number} contains fewer values than its header")
        rows.append(row)
    return _validate_records(rows)


def _decode_geojson(document: dict[str, Any]) -> list[dict[str, Any]]:
    features = document.get("features")
    if not isinstance(features, list):
        raise TypeError("GeoJSON FeatureCollection features must be an array")

    rows: list[dict[str, Any]] = []
    for index, feature in enumerate(features, start=1):
        if not isinstance(feature, dict) or feature.get("type") != "Feature":
            raise TypeError(f"GeoJSON feature {index} must be a Feature object")

        properties = feature.get("properties")
        if properties is None:
            properties = {}
        if not isinstance(properties, dict):
            raise TypeError(f"GeoJSON feature {index} properties must be an object or null")

        geometry = feature.get("geometry")
        if not isinstance(geometry, dict) or geometry.get("type") != "Point":
            raise ValueError(f"GeoJSON feature {index} must contain Point geometry")

        coordinates = geometry.get("coordinates")
        if not isinstance(coordinates, (list, tuple)) or len(coordinates) != 2:
            raise ValueError(f"GeoJSON feature {index} Point must have [longitude, latitude]")
        longitude, latitude = coordinates
        for value in (longitude, latitude):
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValueError(f"GeoJSON feature {index} coordinates must be finite numbers")
            try:
                finite = math.isfinite(value)
            except (OverflowError, ValueError):
                finite = False
            if not finite:
                raise ValueError(
                    f"GeoJSON feature {index} coordinates must be finite numbers"
                )

        row = dict(properties)
        row["lon"] = longitude
        row["lat"] = latitude
        rows.append(row)

    return _validate_records(rows)


def decode_import(raw: bytes, content_type: str) -> list[dict[str, Any]]:
    """Decode a bounded import payload into strict observation dictionaries.

    The API layer enforces the byte limit and applies field aliases and Pydantic
    domain validation after decoding. This module validates format-level
    structure so malformed containers never reach the persistence layer.
    """
    media_type = content_type.split(";", 1)[0].strip().lower()
    if media_type in SUPPORTED_CSV_MEDIA_TYPES:
        return _decode_csv(raw)
    if media_type not in SUPPORTED_JSON_MEDIA_TYPES:
        raise ValueError("Supported formats are JSON, GeoJSON and CSV")

    document = json.loads(raw.decode("utf-8-sig"))
    if isinstance(document, list):
        rows = document
    elif isinstance(document, dict) and isinstance(document.get("observations"), list):
        rows = document["observations"]
    elif isinstance(document, dict) and document.get("type") == "FeatureCollection":
        return _decode_geojson(document)
    else:
        raise ValueError(
            "JSON must be an array, observations object, or GeoJSON FeatureCollection"
        )
    return _validate_records(rows)
