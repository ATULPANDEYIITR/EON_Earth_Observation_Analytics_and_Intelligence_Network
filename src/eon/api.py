"""Versioned FastAPI endpoints for the EON geospatial intelligence workspace."""
from __future__ import annotations

import csv
import hmac
import io
import json
import math
from datetime import date
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Header, HTTPException, Query, Request, Response
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import ValidationError

from . import __version__
from .analytics import (
    INDEX_NAMES,
    change_alerts,
    enrich_observation,
    index_value,
    quality_summary,
    site_summaries,
    summarize,
    trends,
)
from .audit import AuditIntegrityError, AuditLog
from .config import Settings
from .models import ImportResult, Observation, ObservationCreate
from .repository import ObservationStore

STATIC_DIR = Path(__file__).resolve().parent / "static"


def _normalize_record(record: dict[str, Any]) -> dict[str, Any]:
    row = dict(record)
    aliases = {
        "latitude": "lat", "longitude": "lon", "site": "site_name",
        "acquired": "acquired_at", "datetime": "acquired_at",
        "cloud_cover": "cloud_cover_pct", "swir": "swir1",
    }
    for alias, canonical in aliases.items():
        if alias in row and canonical not in row:
            row[canonical] = row.pop(alias)
    if row.get("site_name") and not row.get("site_id"):
        row["site_id"] = str(row["site_name"]).strip().lower().replace(" ", "-")[:64]
    return row


def _decode_import(raw: bytes, content_type: str) -> list[dict[str, Any]]:
    media = content_type.split(";", 1)[0].strip().lower()
    if media in {"text/csv", "application/csv"}:
        rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))
    elif media in {"application/json", "application/geo+json", "application/vnd.geo+json", ""}:
        document = json.loads(raw.decode("utf-8-sig"))
        if isinstance(document, list):
            rows = document
        elif isinstance(document, dict) and isinstance(document.get("observations"), list):
            rows = document["observations"]
        elif isinstance(document, dict) and document.get("type") == "FeatureCollection":
            rows = []
            for feature in document.get("features", []):
                if not isinstance(feature, dict):
                    raise TypeError("GeoJSON features must be objects")
                properties = dict(feature.get("properties") or {})
                geometry = feature.get("geometry") or {}
                if geometry.get("type") == "Point":
                    coordinates = geometry.get("coordinates") or []
                    if len(coordinates) != 2:
                        raise ValueError("Point geometry needs exactly two coordinates")
                    properties["lon"], properties["lat"] = coordinates
                rows.append(properties)
        else:
            raise ValueError("JSON must be an array, observations object, or GeoJSON FeatureCollection")
    else:
        raise ValueError("Supported formats are JSON, GeoJSON and CSV")
    if not rows or len(rows) > 5000:
        raise ValueError("Import must contain between 1 and 5,000 records")
    if any(not isinstance(row, dict) for row in rows):
        raise TypeError("Every imported record must be an object")
    return [_normalize_record(row) for row in rows]


def _authorize(token: str | None, authorization: str | None) -> None:
    if token is None:
        return
    parts = authorization.strip().split(None, 1) if authorization else []
    supplied = parts[1].strip() if len(parts) == 2 and parts[0].casefold() == "bearer" else ""
    if not hmac.compare_digest(supplied, token):
        raise HTTPException(
            401, "A valid bearer token is required for write operations.",
            headers={"WWW-Authenticate": "Bearer"},
        )


def _parse_bbox(value: str | None) -> tuple[float, float, float, float] | None:
    if value is None:
        return None
    try:
        parts = [float(item.strip()) for item in value.split(",")]
    except ValueError as exc:
        raise HTTPException(422, "bbox must be min_lon,min_lat,max_lon,max_lat") from exc
    if len(parts) != 4 or not all(math.isfinite(part) for part in parts):
        raise HTTPException(422, "bbox must contain four finite numbers")
    min_lon, min_lat, max_lon, max_lat = parts
    if not (-180 <= min_lon < max_lon <= 180 and -90 <= min_lat < max_lat <= 90):
        raise HTTPException(422, "bbox coordinates are outside WGS 84 bounds or reversed")
    return min_lon, min_lat, max_lon, max_lat


def _csv_safe(value: Any) -> Any:
    """Neutralize spreadsheet formulas in untrusted text without altering numeric values."""
    if isinstance(value, str) and value.lstrip()[:1] in {"=", "+", "-", "@"}:
        return "'" + value
    return value


def create_app(
    data_path: Path | None = None,
    *,
    api_token: str | None = None,
    seed_demo_data: bool | None = None,
    max_import_bytes: int | None = None,
    audit_path: Path | None = None,
) -> FastAPI:
    """Create an application instance; arguments keep tests isolated."""
    settings = Settings.from_environment()
    path = Path(data_path) if data_path is not None else settings.data_path
    token = settings.api_token if api_token is None else api_token
    seed = settings.seed_demo_data if seed_demo_data is None else seed_demo_data
    limit = settings.max_import_bytes if max_import_bytes is None else max_import_bytes
    if not 1_024 <= limit <= 50 * 1024 * 1024:
        raise ValueError("max_import_bytes must be between 1024 and 52428800")
    if token is not None and len(token) < 24:
        raise ValueError("api_token must contain at least 24 characters")
    if settings.environment in {"prod", "production"} and token is None:
        raise ValueError("EON_API_TOKEN is required when EON_ENV is production")
    store = ObservationStore(path, seed_data=seed)
    audit_file = Path(audit_path) if audit_path is not None else path.with_name("audit.jsonl")
    audit_log = AuditLog(audit_file)
    app = FastAPI(
        title="EON | Earth Observation Analytics & Intelligence Network",
        version=__version__,
        description="Earth-observation ingestion, spectral analytics, metadata QA and change screening.",
        docs_url="/api/docs", redoc_url="/api/redoc", openapi_url="/api/openapi.json",
    )
    app.state.observation_store = store
    app.state.audit_log = audit_log
    app.state.settings = {
        "api_token_enabled": token is not None,
        "max_import_bytes": limit,
        "storage_mode": "single-process-json",
    }

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        policy = (
            "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
            "connect-src 'self'; font-src 'self'; object-src 'none'; base-uri 'self'; "
            "frame-ancestors 'none'"
        )
        if request.url.path in {"/api/docs", "/api/redoc"}:
            policy = (
                "default-src 'self'; script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
                "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
                "img-src 'self' data: https://fastapi.tiangolo.com; "
                "connect-src 'self'; font-src 'self' https://cdn.jsdelivr.net; "
                "object-src 'none'; base-uri 'self'; frame-ancestors 'none'"
            )
        response.headers.setdefault("Content-Security-Policy", policy)
        if request.url.scheme == "https":
            response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
        return response

    def ensure_audit_integrity() -> None:
        verification = audit_log.verify()
        if not verification["valid"]:
            raise HTTPException(
                status_code=503,
                detail=(
                    "Audit log integrity check failed; no observation write was attempted. "
                    "Use /api/v1/audit/verify and preserve the original log."
                ),
            )

    def record_audit(action: str, resource_type: str, resource_id: str,
                     details: dict[str, Any] | None = None) -> None:
        actor = "configured-bearer" if token is not None else "local-development"
        try:
            audit_log.append(
                action=action,
                resource_type=resource_type,
                resource_id=resource_id,
                actor=actor,
                details=details or {},
            )
        except (AuditIntegrityError, OSError) as exc:
            raise HTTPException(
                status_code=503,
                detail=(
                    "Audit log is unavailable; the observation write may already have "
                    "been persisted. Verify the audit log before retrying."
                ),
            ) from exc

    @app.get("/api/v1/audit/events", tags=["operations"])
    def audit_events(
        limit: int = Query(default=100, ge=1, le=500),
        offset: int = Query(default=0, ge=0),
        action: str | None = Query(default=None, max_length=80),
        authorization: str | None = Header(default=None),
    ):
        _authorize(token, authorization)
        try:
            items = audit_log.list_events(limit=limit, offset=offset, action=action)
        except AuditIntegrityError as exc:
            raise HTTPException(
                status_code=503,
                detail="Audit log integrity check failed; use /api/v1/audit/verify.",
            ) from exc
        return {"items": items, "limit": limit, "offset": offset}

    @app.get("/api/v1/audit/verify", tags=["operations"])
    def audit_verify(authorization: str | None = Header(default=None)):
        _authorize(token, authorization)
        return audit_log.verify()

    @app.get("/api/v1/health", tags=["system"])
    def health():
        return {"status": "ok", "service": "eon", "version": __version__}

    @app.get("/api/v1/metadata", tags=["system"])
    def metadata():
        return {
            "name": "EON Earth Observation Analytics and Intelligence Network",
            "version": __version__, "environment": settings.environment,
            "demo_data_enabled_on_first_run": seed,
            "api_token_required_for_writes": token is not None,
            "storage_mode": "single-process-json",
            "supported_import_formats": ["application/json", "application/geo+json", "text/csv"],
            "spectral_indices": [item.upper() for item in INDEX_NAMES],
            "trend_intervals": ["daily", "weekly", "monthly"],
        }

    @app.get("/api/v1/regions", tags=["observations"])
    def regions():
        return sorted({item.region for item in store.list()}, key=str.casefold)

    @app.get("/api/v1/sites", tags=["observations"])
    def sites(region: str | None = None):
        rows = store.list()
        if region:
            rows = [item for item in rows if item.region.casefold() == region.casefold()]
        return site_summaries(rows)

    @app.get("/api/v1/observations", tags=["observations"])
    def observations(
        region: str | None = None,
        site_id: str | None = None,
        sensor: str | None = None,
        q: str | None = Query(default=None, max_length=120),
        from_date: date | None = None,
        to_date: date | None = None,
        max_cloud_cover: float | None = Query(default=None, ge=0, le=100),
        index: str | None = Query(default=None, pattern="^(ndvi|ndmi|ndbi)$"),
        min_index: float | None = Query(default=None, ge=-1, le=1),
        max_index: float | None = Query(default=None, ge=-1, le=1),
        min_quality_score: float | None = Query(default=None, ge=0, le=100),
        bbox: str | None = Query(default=None, max_length=100),
        limit: int = Query(default=200, ge=1, le=500),
        offset: int = Query(default=0, ge=0),
    ):
        if from_date and to_date and from_date > to_date:
            raise HTTPException(422, "from_date must be on or before to_date")
        if min_index is not None and max_index is not None and min_index > max_index:
            raise HTTPException(422, "min_index must be on or below max_index")
        bounds = _parse_bbox(bbox)
        rows = store.list()
        for value, field in (
            (region, lambda item: item.region),
            (site_id, lambda item: item.site_id),
            (sensor, lambda item: item.sensor),
        ):
            if value:
                rows = [item for item in rows if field(item).casefold() == value.casefold()]
        if from_date:
            rows = [item for item in rows if item.acquired_at.date() >= from_date]
        if to_date:
            rows = [item for item in rows if item.acquired_at.date() <= to_date]
        if max_cloud_cover is not None:
            rows = [item for item in rows if item.cloud_cover_pct <= max_cloud_cover]
        if q:
            needle = q.casefold()
            rows = [item for item in rows if needle in
                    f"{item.site_name} {item.region} {item.sensor} {item.site_id}".casefold()]
        if bounds:
            min_lon, min_lat, max_lon, max_lat = bounds
            rows = [item for item in rows if min_lon <= item.lon <= max_lon
                    and min_lat <= item.lat <= max_lat]
        if index or min_index is not None or max_index is not None:
            selected_index = index or "ndvi"
            filtered = []
            for item in rows:
                value = index_value(item, selected_index)
                if value is not None and (min_index is None or value >= min_index)                         and (max_index is None or value <= max_index):
                    filtered.append(item)
            rows = filtered
        if min_quality_score is not None:
            rows = [item for item in rows
                    if enrich_observation(item)["metadata_quality_score"] >= min_quality_score]
        rows.sort(key=lambda item: item.acquired_at, reverse=True)
        return {
            "items": [enrich_observation(item) for item in rows[offset:offset + limit]],
            "total": len(rows), "limit": limit, "offset": offset,
        }

    @app.get("/api/v1/observations/{observation_id}", tags=["observations"])
    def observation_detail(observation_id: str):
        item = store.get(observation_id)
        if item is None:
            raise HTTPException(404, "Observation not found")
        return enrich_observation(item)

    @app.post("/api/v1/observations", status_code=201, tags=["observations"])
    def create_observation(observation: ObservationCreate, authorization: str | None = Header(default=None)):
        _authorize(token, authorization)
        ensure_audit_integrity()
        _created, skipped = store.add_many([observation])
        if skipped:
            raise HTTPException(409, "An observation with this ID already exists")
        record_audit("observation.created", "observation", observation.id)
        return enrich_observation(store.get(observation.id) or observation)

    @app.post("/api/v1/observations/import", status_code=201, response_model=ImportResult,
              tags=["ingestion"])
    async def import_observations(request: Request, authorization: str | None = Header(default=None)):
        _authorize(token, authorization)
        ensure_audit_integrity()
        declared = request.headers.get("content-length")
        if declared:
            try:
                if int(declared) > limit:
                    raise HTTPException(413, f"Import exceeds the {limit}-byte limit")
            except ValueError as exc:
                raise HTTPException(400, "Invalid Content-Length header") from exc
        body = bytearray()
        async for chunk in request.stream():
            body.extend(chunk)
            if len(body) > limit:
                raise HTTPException(413, f"Import exceeds the {limit}-byte limit")
        try:
            rows = _decode_import(bytes(body), request.headers.get("content-type", "application/json"))
            parsed = [Observation.model_validate(row) for row in rows]
        except ValidationError as exc:
            raise HTTPException(422, detail=exc.errors(include_url=False)) from exc
        except (UnicodeDecodeError, json.JSONDecodeError, csv.Error, ValueError, TypeError) as exc:
            raise HTTPException(400, f"Invalid import: {exc}") from exc
        try:
            created, skipped = store.add_many(parsed)
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc
        record_audit(
            "observation.imported",
            "observation_batch",
            "import",
            {"created": created, "skipped_duplicates": skipped, "total_received": len(parsed)},
        )
        return ImportResult(
            created=created, skipped_duplicates=skipped, total_received=len(parsed),
            message="Import processed; duplicate IDs were skipped.",
        )

    @app.delete("/api/v1/observations/{observation_id}", status_code=204, tags=["observations"])
    def delete_observation(observation_id: str, authorization: str | None = Header(default=None)):
        _authorize(token, authorization)
        ensure_audit_integrity()
        if not store.delete(observation_id):
            raise HTTPException(404, "Observation not found")
        record_audit("observation.deleted", "observation", observation_id)
        return Response(status_code=204)

    @app.get("/api/v1/analytics/summary", tags=["analytics"])
    def analytics_summary(region: str | None = None):
        rows = store.list()
        if region:
            rows = [item for item in rows if item.region.casefold() == region.casefold()]
        result = summarize(rows)
        result["alert_count"] = len(change_alerts(rows))
        return result

    @app.get("/api/v1/analytics/quality", tags=["analytics"])
    def analytics_quality(region: str | None = None):
        rows = store.list()
        if region:
            rows = [item for item in rows if item.region.casefold() == region.casefold()]
        return quality_summary(rows)

    @app.get("/api/v1/analytics/trends", tags=["analytics"])
    def analytics_trends(
        site_id: str | None = None,
        index: str = Query(default="ndvi", pattern="^(ndvi|ndmi|ndbi)$"),
        interval: str = Query(default="daily", pattern="^(daily|weekly|monthly)$"),
    ):
        return trends(store.list(), site_id=site_id, index=index, interval=interval)

    @app.get("/api/v1/analytics/alerts", tags=["analytics"])
    def analytics_alerts(
        severity: str | None = Query(default=None, pattern="^(high|medium)$"),
        threshold: float = Query(default=.15, gt=0, le=1),
        index: str = Query(default="ndvi", pattern="^(ndvi|ndmi|ndbi)$"),
        max_cloud_cover: float = Query(default=50, ge=0, le=100),
    ):
        alerts = change_alerts(store.list(), threshold, index, max_cloud_cover)
        return [row for row in alerts if not severity or row["severity"] == severity]

    @app.get("/api/v1/analytics/compare/{site_id}", tags=["analytics"])
    def compare_site(site_id: str):
        rows = sorted(
            [item for item in store.list() if item.site_id.casefold() == site_id.casefold()],
            key=lambda item: item.acquired_at,
        )
        if not rows:
            raise HTTPException(404, "Site not found")
        first, last = enrich_observation(rows[0]), enrich_observation(rows[-1])
        a, b = first["ndvi"], last["ndvi"]
        return {
            "site_id": site_id, "site_name": last["site_name"],
            "baseline": first, "latest": last,
            "ndvi_delta": round(b - a, 4) if a is not None and b is not None else None,
            "observations": [enrich_observation(item) for item in rows],
        }

    @app.get("/api/v1/analytics/sites/{site_id}", tags=["analytics"])
    def site_profile(
        site_id: str,
        index: str = Query(default="ndvi", pattern="^(ndvi|ndmi|ndbi)$"),
        interval: str = Query(default="monthly", pattern="^(daily|weekly|monthly)$"),
    ):
        rows = [item for item in store.list() if item.site_id.casefold() == site_id.casefold()]
        if not rows:
            raise HTTPException(404, "Site not found")
        rows.sort(key=lambda item: item.acquired_at)
        return {
            "site": site_summaries(rows)[0],
            "selected_index": index.upper(),
            "trend_interval": interval,
            "trend": trends(rows, site_id=site_id, index=index, interval=interval),
            "observations": [enrich_observation(item) for item in rows],
        }

    @app.get("/api/v1/export.csv", tags=["ingestion"])
    def export_csv():
        fields = [
            "id", "site_id", "site_name", "region", "sensor", "acquired_at",
            "lat", "lon", "cloud_cover_pct", "blue", "red", "nir", "swir1",
            "ndvi", "ndmi", "ndbi", "metadata_quality_score", "quality_tier", "source",
        ]
        output = io.StringIO()
        writer = csv.DictWriter(output, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for item in sorted(store.list(), key=lambda row: row.acquired_at):
            writer.writerow({key: _csv_safe(value) for key, value in enrich_observation(item).items()})
        return StreamingResponse(
            iter([output.getvalue()]), media_type="text/csv",
            headers={"Content-Disposition": "attachment; filename=eon-observations.csv"},
        )

    @app.get("/api/v1/export.geojson", tags=["ingestion"])
    def export_geojson():
        features = []
        for item in store.list():
            properties = enrich_observation(item)
            features.append({
                "type": "Feature", "id": item.id,
                "geometry": {"type": "Point", "coordinates": [item.lon, item.lat]},
                "properties": properties,
            })
        return {
            "type": "FeatureCollection",
            "name": "EON observation export",
            "features": features,
        }

    @app.get("/", include_in_schema=False)
    def index():
        return FileResponse(STATIC_DIR / "index.html")

    app.mount("/assets", StaticFiles(directory=STATIC_DIR), name="assets")
    return app
