# EON — Earth Observation Analytics & Intelligence Network

EON is a self-hosted workspace for analysing prepared satellite-derived observations. It combines a responsive intelligence dashboard, validated observation catalogue, spectral-index calculations, temporal screening, and a versioned API.

> **Data provenance:** the first-run sample records are synthetic demonstrations, not live satellite scenes or verified environmental events. EON calculates indices from the reflectance values supplied to it; it does not download imagery, perform atmospheric correction, or classify pixels.

## Capabilities

- **Operational dashboard:** observation/site metrics, geographic site footprint, site register, analyst screening queue, CSV export and file ingestion.
- **Spectral analytics:** NDVI, NDMI and NDBI using normalized difference; zero-denominator cases are returned as unavailable rather than fabricated.
- **Temporal intelligence:** site trends, baseline/latest comparisons, and review-priority signals for material NDVI declines.
- **Ingestion:** JSON arrays, GeoJSON Point FeatureCollections and CSV with row-level validation, duplicate handling and configurable request-size limits.
- **API:** FastAPI, generated OpenAPI/Swagger documentation, optional bearer-token protection for write endpoints.
- **Operations:** atomic single-node JSON persistence, Docker image, Compose deployment, health check, CI, and environment-based configuration.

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

On Linux/macOS, activate with `source .venv/bin/activate` instead.

For runtime-only installation use `pip install -r requirements.txt`. Run verification with `python -m pytest -q`, `ruff check src main.py tests`, and `python -m compileall -q src main.py tests`.

## Docker deployment

```bash
docker compose up --build -d
docker compose logs -f eon
docker compose down
```

Compose persists data in the `eon-data` named volume. The container runs as a non-root user, drops Linux capabilities, enables `no-new-privileges`, uses a read-only root filesystem and mounts temporary space separately. Set an ingress TLS endpoint before exposing the service outside a trusted network.

## Configuration

Copy `.env.example` to `.env`. The application reads existing process environment values first; the simple dotenv loader does not execute shell expansion.

| Variable | Default | Purpose |
|---|---|---|
| `EON_ENV` | `development` | Environment label |
| `EON_HOST` | `127.0.0.1` | Bind address; Compose sets `0.0.0.0` |
| `EON_PORT` | `8000` | HTTP port |
| `EON_RELOAD` | `false` | Development reload |
| `EON_DATA_PATH` | `.data/observations.json` | JSON store path |
| `EON_SEED_DEMO_DATA` | `true` | Seed synthetic records on first run only |
| `EON_API_TOKEN` | empty | Optional bearer token for create/import/delete |
| `EON_MAX_IMPORT_BYTES` | `5242880` | Import byte ceiling (1 KiB–50 MiB) |

Use a randomly generated token of at least 24 characters for network-accessible deployments. Never commit real `.env` files or credentials. If no token is configured, write endpoints are open; bind to loopback or configure authentication before exposing the API.

## API overview

| Method | Path | Description |
|---|---|---|
| GET | `/api/v1/health` | Health check |
| GET | `/api/v1/metadata` | Capabilities and runtime settings |
| GET | `/api/v1/observations` | Filtered, paginated catalogue |
| GET | `/api/v1/observations/{id}` | Observation detail and indices |
| POST | `/api/v1/observations` | Create one record |
| POST | `/api/v1/observations/import` | Import JSON, GeoJSON or CSV |
| DELETE | `/api/v1/observations/{id}` | Delete a record |
| GET | `/api/v1/sites` | Site-level latest summaries |
| GET | `/api/v1/regions` | Region list |
| GET | `/api/v1/analytics/summary` | Workspace statistics |
| GET | `/api/v1/analytics/trends` | Daily mean NDVI |
| GET | `/api/v1/analytics/alerts` | Change-screening signals |
| GET | `/api/v1/analytics/compare/{site_id}` | First/latest site comparison |
| GET | `/api/v1/export.csv` | Enriched CSV download |

The interactive Swagger UI is at `/api/docs`, ReDoc at `/api/redoc`, and the OpenAPI document at `/api/openapi.json`.

### Observation contract

Each row describes one site and one acquisition timestamp. Required fields: `site_id`, `site_name`, `region`, timezone-aware `acquired_at`, WGS 84 `lat` / `lon`, and finite `red`, `nir`, `swir1` reflectance fractions in [0, 1]. `blue`, `sensor`, `cloud_cover_pct`, and `source` have defaults. Unknown fields are rejected. CSV/JSON aliases include `latitude`, `longitude`, `site`, `acquired`, `datetime`, `cloud_cover`, and `swir`.

### Index definitions

- NDVI = (NIR − Red) / (NIR + Red)
- NDMI = (NIR − SWIR1) / (NIR + SWIR1)
- NDBI = (SWIR1 − NIR) / (SWIR1 + NIR)

All are unitless normalized differences. Ensure bands and processing methods are comparable across scenes. EON does not infer sensor band mapping or rescale digital numbers. A low-NDVI alert is a screening heuristic; analysts must inspect source imagery, cloud masks, seasonality and processing provenance.

## Architecture

```text
Browser dashboard ── HTTPS/API ── FastAPI routes
                                      │
                        Pydantic validation models
                                      │
                         Analytics and screening
                                      │
                    Atomic JSON observation store
                                      │
                           Persistent data volume
```

The JSON repository is suitable for a single application process / single node. It uses a process-local lock and atomic file replacement. For multiple workers or replicas, replace it with a transactional database adapter before scaling horizontally.

## Security and privacy

- Bearer authentication can guard create, import and delete operations.
- Imports are size-limited while streaming and validated as a whole before persistence.
- Responses include browser security headers and a restrictive same-origin Content Security Policy.
- The container runs non-root with a read-only filesystem and dropped capabilities.
- Do not expose the service without TLS, a strong token, network access controls, backups and an operational data-retention policy.
- Never load untrusted file paths or treat uploaded strings as executable code.

## Troubleshooting

- **Port in use:** set `EON_PORT` to another local port.
- **No site records:** enable first-run demo seeding or import a prepared dataset.
- **401 on import:** configure a 24+ character `EON_API_TOKEN` and supply it in the UI/API bearer header.
- **422 on import:** inspect field-level errors; timestamps must include a timezone and reflectance must be finite in [0, 1].
- **413 on import:** raise `EON_MAX_IMPORT_BYTES` within the documented limit.
- **Store fails on startup:** inspect the configured JSON path and restore a known-good backup; malformed stores are not silently overwritten.
- **Unexpected change alerts:** compare sensors, acquisition geometry, cloud masks, seasonal timing and upstream correction before drawing conclusions.

## Development

See [PLAN.md](PLAN.md), [PROGRESS.md](PROGRESS.md), [CHANGELOG.md](CHANGELOG.md), [API reference](docs/API.md) and [data dictionary](docs/DATA_DICTIONARY.md). CI runs Ruff, Python compilation, pytest and a Docker image build on pushes and pull requests.

## License

No license was present in the starter repository; no license is asserted or added by this implementation.
