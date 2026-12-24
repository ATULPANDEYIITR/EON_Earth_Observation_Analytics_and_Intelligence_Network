"""FastAPI application and versioned API for EON."""
from __future__ import annotations

import csv
import hmac
import io
import json
from datetime import date
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Header, HTTPException, Query, Request, Response
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import ValidationError

from . import __version__
from .analytics import change_alerts, enrich_observation, site_summaries, summarize, trends
from .config import Settings
from .models import ImportResult, Observation, ObservationCreate
from .repository import ObservationStore

STATIC_DIR = Path(__file__).resolve().parent / "static"


def _normalize_record(record: dict[str, Any]) -> dict[str, Any]:
    row = dict(record)
    aliases = {"latitude": "lat", "longitude": "lon", "site": "site_name",
               "acquired": "acquired_at", "datetime": "acquired_at",
               "cloud_cover": "cloud_cover_pct", "swir": "swir1"}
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
                    raise ValueError("GeoJSON features must be objects")
                properties = dict(feature.get("properties") or {})
                geometry = feature.get("geometry") or {}
                if geometry.get("type") == "Point":
                    coordinates = geometry.get("coordinates") or []
                    if len(coordinates) < 2:
                        raise ValueError("Point geometry needs longitude and latitude")
                    properties["lon"], properties["lat"] = coordinates[:2]
                rows.append(properties)
        else:
            raise ValueError("JSON must be an array, observations object, or GeoJSON FeatureCollection")
    else:
        raise ValueError("Supported formats are JSON, GeoJSON and CSV")
    if not rows or len(rows) > 5000:
        raise ValueError("Import must contain between 1 and 5,000 records")
    if any(not isinstance(row, dict) for row in rows):
        raise ValueError("Every imported record must be an object")
    return [_normalize_record(row) for row in rows]


def _authorize(token: str | None, authorization: str | None) -> None:
    if token is None:
        return
    supplied = authorization.removeprefix("Bearer ").strip() if authorization else ""
    if not hmac.compare_digest(supplied, token):
        raise HTTPException(401, "A valid bearer token is required for write operations.",
                            headers={"WWW-Authenticate": "Bearer"})


def create_app(data_path: Path | None = None, *, api_token: str | None = None,
               seed_demo_data: bool | None = None, max_import_bytes: int | None = None) -> FastAPI:
    settings = Settings.from_environment()
    path = Path(data_path) if data_path is not None else settings.data_path
    token = settings.api_token if api_token is None else api_token
    seed = settings.seed_demo_data if seed_demo_data is None else seed_demo_data
    limit = settings.max_import_bytes if max_import_bytes is None else max_import_bytes
    if not 1024 <= limit <= 50 * 1024 * 1024:
        raise ValueError("max_import_bytes must be between 1024 and 52428800")
    if token is not None and len(token) < 24:
        raise ValueError("api_token must contain at least 24 characters")
    store = ObservationStore(path, seed_data=seed)
    app = FastAPI(title="EON | Earth Observation Analytics & Intelligence Network",
                  version=__version__, description="Earth-observation ingestion, spectral analytics and change screening.",
                  docs_url="/api/docs", redoc_url="/api/redoc", openapi_url="/api/openapi.json")
    app.state.observation_store = store
    app.state.settings = {"api_token_enabled": token is not None, "max_import_bytes": limit}

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        response.headers.setdefault("Content-Security-Policy",
            "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
            "connect-src 'self'; font-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'")
        return response

    @app.get("/api/v1/health", tags=["system"])
    def health():
        return {"status": "ok", "service": "eon", "version": __version__}

    @app.get("/api/v1/metadata", tags=["system"])
    def metadata():
        return {"name": "EON Earth Observation Analytics and Intelligence Network",
                "version": __version__, "environment": settings.environment,
                "demo_data_enabled_on_first_run": seed, "api_token_required_for_writes": token is not None,
                "supported_import_formats": ["application/json", "application/geo+json", "text/csv"],
                "spectral_indices": ["NDVI", "NDMI", "NDBI"]}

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
    def observations(region: str | None = None, site_id: str | None = None,
                     sensor: str | None = None, q: str | None = Query(default=None, max_length=120),
                     from_date: date | None = None, to_date: date | None = None,
                     max_cloud_cover: float | None = Query(default=None, ge=0, le=100),
                     limit: int = Query(default=200, ge=1, le=500), offset: int = Query(default=0, ge=0)):
        if from_date and to_date and from_date > to_date:
            raise HTTPException(422, "from_date must be on or before to_date")
        rows = store.list()
        for value, field in ((region, lambda x: x.region), (site_id, lambda x: x.site_id),
                             (sensor, lambda x: x.sensor)):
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
        rows.sort(key=lambda item: item.acquired_at, reverse=True)
        return {"items": [enrich_observation(item) for item in rows[offset:offset + limit]],
                "total": len(rows), "limit": limit, "offset": offset}

    @app.get("/api/v1/observations/{observation_id}", tags=["observations"])
    def observation_detail(observation_id: str):
        item = store.get(observation_id)
        if item is None:
            raise HTTPException(404, "Observation not found")
        return enrich_observation(item)

    @app.post("/api/v1/observations", status_code=201, tags=["observations"])
    def create_observation(observation: ObservationCreate, authorization: str | None = Header(default=None)):
        _authorize(token, authorization)
        created, skipped = store.add_many([observation])
        if skipped:
            raise HTTPException(409, "An observation with this ID already exists")
        return enrich_observation(store.get(observation.id) or observation)

    @app.post("/api/v1/observations/import", status_code=201, response_model=ImportResult, tags=["ingestion"])
    async def import_observations(request: Request, authorization: str | None = Header(default=None)):
        _authorize(token, authorization)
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
        except (UnicodeDecodeError, json.JSONDecodeError, csv.Error, ValueError) as exc:
            raise HTTPException(400, f"Invalid import: {exc}") from exc
        try:
            created, skipped = store.add_many(parsed)
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc
        return ImportResult(created=created, skipped_duplicates=skipped, total_received=len(parsed),
                            message="Import processed; duplicate IDs were skipped.")

    @app.delete("/api/v1/observations/{observation_id}", status_code=204, tags=["observations"])
    def delete_observation(observation_id: str, authorization: str | None = Header(default=None)):
        _authorize(token, authorization)
        if not store.delete(observation_id):
            raise HTTPException(404, "Observation not found")
        return Response(status_code=204)

    @app.get("/api/v1/analytics/summary", tags=["analytics"])
    def analytics_summary(region: str | None = None):
        rows = store.list()
        if region:
            rows = [item for item in rows if item.region.casefold() == region.casefold()]
        summary = summarize(rows)
        summary["alert_count"] = len(change_alerts(rows))
        return summary

    @app.get("/api/v1/analytics/trends", tags=["analytics"])
    def analytics_trends(site_id: str | None = None):
        return trends(store.list(), site_id=site_id)

    @app.get("/api/v1/analytics/alerts", tags=["analytics"])
    def analytics_alerts(severity: str | None = Query(default=None, pattern="^(high|medium)$"),
                         threshold: float = Query(default=.15, gt=0, le=1)):
        rows = change_alerts(store.list(), threshold)
        return [row for row in rows if not severity or row["severity"] == severity]

    @app.get("/api/v1/analytics/compare/{site_id}", tags=["analytics"])
    def compare_site(site_id: str):
        rows = sorted([item for item in store.list() if item.site_id.casefold() == site_id.casefold()],
                      key=lambda item: item.acquired_at)
        if not rows:
            raise HTTPException(404, "Site not found")
        first, last = enrich_observation(rows[0]), enrich_observation(rows[-1])
        a, b = first["ndvi"], last["ndvi"]
        return {"site_id": site_id, "site_name": last["site_name"], "baseline": first,
                "latest": last, "ndvi_delta": round(b - a, 4) if a is not None and b is not None else None,
                "observations": [enrich_observation(item) for item in rows]}

    @app.get("/api/v1/export.csv", tags=["ingestion"])
    def export_csv():
        fields = ["id", "site_id", "site_name", "region", "sensor", "acquired_at", "lat", "lon",
                  "cloud_cover_pct", "blue", "red", "nir", "swir1", "ndvi", "ndmi", "ndbi", "source"]
        output = io.StringIO()
        writer = csv.DictWriter(output, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for item in sorted(store.list(), key=lambda row: row.acquired_at):
            writer.writerow(enrich_observation(item))
        return StreamingResponse(iter([output.getvalue()]), media_type="text/csv",
            headers={"Content-Disposition": "attachment; filename=eon-observations.csv"})

    @app.get("/", include_in_schema=False)
    def index():
        return FileResponse(STATIC_DIR / "index.html")

    app.mount("/assets", StaticFiles(directory=STATIC_DIR), name="assets")
    return app
