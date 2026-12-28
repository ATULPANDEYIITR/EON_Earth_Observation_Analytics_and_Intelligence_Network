# EON — Earth Observation Analytics & Intelligence Network

EON is a self-hosted analyst workspace for prepared satellite-derived observations. It combines a responsive command-centre dashboard, validated point-observation catalogue, spectral analytics, metadata quality screening, temporal trend analysis, candidate change signals, interoperable geospatial import/export, and a verifiable audit history.

> **Data provenance:** first-run records are synthetic demonstrations, not live satellite scenes or verified environmental events. EON calculates indices from supplied reflectance fractions. It does not download provider imagery, perform atmospheric correction, classify pixels, or establish causation.

## Capabilities

- **Analyst dashboard:** observation metrics, WGS 84 coordinate distribution, site/region search, quality profile, time-series chart, change queue, and data operations.
- **Spectral analytics:** NDVI, NDMI and NDBI with zero-denominator handling; daily, weekly and monthly aggregation; per-site linear trend direction, 30-day slope and R².
- **Metadata quality screen:** transparent heuristic score and flags using cloud cover, sensor metadata and synthetic-data provenance. This is not a calibrated pixel QA score.
- **Change screening:** configurable index threshold and maximum cloud-cover gate across adjacent observations; severity and confidence labels; not verified incident detection.
- **Geospatial catalogue:** site profiles, WGS 84 bounding-box filters, date/sensor/region/index/quality filters, pagination, and CSV/GeoJSON export.
- **Ingestion:** JSON arrays, GeoJSON Point FeatureCollections and CSV; strict row validation, duplicate handling, batch-level validation, streaming request-size limits.
- **API and security:** FastAPI/OpenAPI, optional bearer authentication in development, mandatory bearer token in production mode, security headers, formula-safe CSV export.
- **Operations:** atomic single-node JSON persistence, hash-chained write audit log, non-root hardened Docker image, production Compose profile, health check, GitHub Actions CI.

## Quick start

Python 3.11 or newer is recommended.

```powershell
# Windows PowerShell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements-dev.txt
Copy-Item .env.example .env
python main.py
```

Open http://127.0.0.1:8000. API documentation: http://127.0.0.1:8000/api/docs.

On Linux/macOS, activate with `source .venv/bin/activate` instead. Runtime-only installation uses `pip install -r requirements.txt`.

Run the verification suite:

```bash
python -m pytest -q
ruff check src main.py tests
python -m compileall -q src main.py tests
```

## Production Docker deployment

The Compose service always runs in production mode. It refuses to start unless `EON_API_TOKEN` is configured (at least 24 characters).

```powershell
Copy-Item .env.example .env
# Generate a strong token, then place it in .env as EON_API_TOKEN.
[Convert]::ToHexString([Security.Cryptography.RandomNumberGenerator]::GetBytes(32))
# Edit .env: set EON_ENV=production and EON_API_TOKEN=<generated value>
docker compose up --build -d
docker compose logs -f eon
```

Compose persists observations in the `eon-data` named volume. The container runs as a non-root user, drops Linux capabilities, enables `no-new-privileges`, uses a read-only root filesystem and provides a dedicated temporary filesystem. Terminate with `docker compose down`; the named data volume is retained unless explicitly removed.

Place the service behind HTTPS/TLS and network access controls. Back up the named volume or configured data file using a consistent backup procedure. Do not expose the unauthenticated development profile to an untrusted network.

## Configuration

Copy `.env.example` to `.env`. Process environment variables take precedence; the simple dotenv loader does not execute shell expansion.

| Variable | Default | Purpose |
|---|---|---|
| `EON_ENV` | `development` | Environment label; production requires a write token |
| `EON_HOST` | `127.0.0.1` | Bind address; Compose sets `0.0.0.0` |
| `EON_PORT` | `8000` | HTTP port |
| `EON_RELOAD` | `false` | Development reload |
| `EON_DATA_PATH` | `.data/observations.json` | JSON store path |
| `EON_SEED_DEMO_DATA` | `true` | Seed synthetic records on first run only |
| `EON_API_TOKEN` | empty | Bearer token for create/import/delete; mandatory in production |
| `EON_MAX_IMPORT_BYTES` | `5242880` | Import byte ceiling (1 KiB–50 MiB) |

Generate a strong token, for example with `[Convert]::ToHexString([Security.Cryptography.RandomNumberGenerator]::GetBytes(32))` in PowerShell. Never commit real `.env` files or credentials. Development mode without a token leaves write endpoints open, so keep its default loopback bind address.

## API overview

| Method | Path | Description |
|---|---|---|
| GET | `/api/v1/health` | Health check |
| GET | `/api/v1/metadata` | Capabilities and runtime settings |
| GET | `/api/v1/regions` | Region list |
| GET | `/api/v1/sites` | Site-level summaries |
| GET | `/api/v1/observations` | Filtered, paginated catalogue |
| GET | `/api/v1/observations/{id}` | Observation detail and indices |
| POST | `/api/v1/observations` | Create one record |
| POST | `/api/v1/observations/import` | Import JSON, GeoJSON or CSV |
| DELETE | `/api/v1/observations/{id}` | Delete a record |
| GET | `/api/v1/audit/events` | Paginated, filterable write history |
| GET | `/api/v1/audit/verify` | Verify the audit hash chain |
| GET | `/api/v1/analytics/summary` | Workspace statistics |
| GET | `/api/v1/analytics/quality` | Metadata quality distribution |
| GET | `/api/v1/analytics/trends` | Index trends at daily/weekly/monthly intervals |
| GET | `/api/v1/analytics/alerts` | Cloud-gated change-screening signals |
| GET | `/api/v1/analytics/compare/{site_id}` | First/latest site comparison |
| GET | `/api/v1/analytics/sites/{site_id}` | Site profile and selected-index trend |
| GET | `/api/v1/export.csv` | Enriched CSV download |
| GET | `/api/v1/export.geojson` | GeoJSON FeatureCollection download |

Swagger UI is at `/api/docs`, ReDoc at `/api/redoc`, and the OpenAPI document at `/api/openapi.json`. Audit read endpoints use the configured bearer token when authentication is enabled; see [operations guidance](docs/OPERATIONS.md).

### Observation contract

Each row describes one site and one acquisition timestamp. Required fields: `site_id`, `site_name`, `region`, timezone-aware `acquired_at`, WGS 84 `lat` / `lon`, and finite `red`, `nir`, `swir1` reflectance fractions in [0, 1]. `blue`, `sensor`, `cloud_cover_pct`, and `source` have defaults. Unknown fields are rejected. CSV/JSON aliases include `latitude`, `longitude`, `site`, `acquired`, `datetime`, `cloud_cover`, and `swir`.

### Filters and spatial queries

`GET /api/v1/observations` accepts `region`, `site_id`, `sensor`, `q`, `from_date`, `to_date`, `max_cloud_cover`, `index`, `min_index`, `max_index`, `min_quality_score`, `bbox`, `limit` and `offset`. Bounding boxes use `min_lon,min_lat,max_lon,max_lat` in WGS 84 longitude/latitude degrees.

### Index definitions

- NDVI = (NIR − Red) / (NIR + Red)
- NDMI = (NIR − SWIR1) / (NIR + SWIR1)
- NDBI = (SWIR1 − NIR) / (SWIR1 + NIR)

All are unitless normalized differences. Ensure bands and processing methods are comparable across scenes. EON does not infer sensor band mapping or rescale digital numbers.

The metadata-quality screen is intentionally explainable: it is a heuristic based on cloud-cover and sensor metadata, with a synthetic-provenance flag. It is not a substitute for pixel QA bands, cloud masks, atmospheric correction or source-image inspection. Change alerts are analyst review candidates, not confirmed land-cover change or causal findings.

## Architecture and operating limits

```text
Browser dashboard ── HTTPS/API ── FastAPI routes
                                      │
                        Pydantic validation models
                                      │
                   Quality-aware analytics / trends
                                      │
                    Atomic JSON observation store
                                      │
                           Persistent data volume
```

The JSON repository and audit writer are suitable for one application process on one node. They use process-local locks; observation writes use atomic file replacement and audit events use append plus fsync. They are not multi-process transactional storage. For multiple workers or replicas, replace them with transactional database-backed adapters before scaling horizontally. The audit log is stored as `audit.jsonl` beside the configured observation data file.

## Security and privacy

- Production mode refuses to start without a configured bearer token of at least 24 characters.
- Token authentication protects create, import and delete operations.
- Imports are size-limited while streaming and validated as a whole before persistence.
- CSV text cells beginning with spreadsheet formula characters are neutralized during export.
- Successful create, import and delete operations append metadata-only events to a SHA-256 hash chain. The API checks the chain before starting each mutation and rejects new writes when existing corruption is detected. Use `/api/v1/audit/verify` to inspect integrity.
- The hash chain is tamper-evident, not digitally signed or externally immutable; an administrator able to rewrite the whole file can also rebuild its hashes.
- Responses include browser security headers and a restrictive same-origin Content Security Policy.
- The container runs non-root with a read-only filesystem and dropped capabilities.
- Use HTTPS/TLS, network access controls, backups and a data-retention policy before production exposure.

## Troubleshooting

- **Port in use:** set `EON_PORT` to another local port.
- **No site records:** enable first-run demo seeding or import a prepared dataset.
- **Production startup fails:** set `EON_API_TOKEN` to a strong value of at least 24 characters.
- **401 on import:** supply the configured token in the API bearer header or dashboard token field.
- **422 on import:** inspect field-level errors; timestamps must include a timezone and reflectance must be finite in [0, 1].
- **413 on import:** raise `EON_MAX_IMPORT_BYTES` within the documented limit.
- **Store fails on startup:** inspect the configured JSON path and restore a known-good backup; malformed stores are not silently overwritten.
- **Unexpected change alerts:** compare sensors, acquisition geometry, cloud masks, seasonal timing and upstream correction before drawing conclusions.

## Development

See [PLAN.md](PLAN.md), [PROGRESS.md](PROGRESS.md), [CHANGELOG.md](CHANGELOG.md), [API reference](docs/API.md), [operations guide](docs/OPERATIONS.md), [next-stage roadmap](docs/ROADMAP_NEXT.md) and [data dictionary](docs/DATA_DICTIONARY.md). CI runs Ruff, Python compilation, pytest and a Docker image build on pushes and pull requests.

## License

No license was present in the starter repository; no license is asserted or added by this implementation.
