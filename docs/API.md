# EON API reference

The application publishes an OpenAPI contract at `/api/openapi.json`, Swagger UI at `/api/docs`, and ReDoc at `/api/redoc`.

## Authentication

Set `EON_API_TOKEN` to a secret of at least 24 characters to protect create, import and delete endpoints. Production mode (`EON_ENV=production`) refuses to start without this token. Pass it as `Authorization: Bearer <token>`. Read endpoints remain available without a token, except the audit endpoints, which require the configured bearer token whenever one is enabled.

## Responses and error handling

- Invalid model or query parameters: HTTP 422.
- Unknown observation/site: HTTP 404.
- Duplicate record ID on create: HTTP 409.
- Duplicate IDs inside one import batch: HTTP 400; no partial write occurs.
- Unsupported media type, malformed JSON/CSV/GeoJSON or invalid batch: HTTP 400.
- Payload above the configured byte ceiling: HTTP 413.
- Write request with an absent/incorrect configured token: HTTP 401.

## Observation schema

Required fields: `site_id`, `site_name`, `region`, timezone-aware `acquired_at`, `lat`, `lon`, `red`, `nir` and `swir1`. Coordinates use WGS 84 degrees (latitude −90 to 90, longitude −180 to 180). Reflectance values are finite fractions from 0 to 1. Cloud cover is a percentage from 0 to 100. Extra fields are forbidden. The `source` property records processing provenance.

## Catalogue filters

`GET /api/v1/observations` accepts:

| Parameter | Meaning |
|---|---|
| `region`, `site_id`, `sensor` | Case-insensitive exact filters |
| `q` | Search site, region, sensor and site ID |
| `from_date`, `to_date` | Inclusive acquisition-date filters |
| `max_cloud_cover` | Cloud cover percentage ceiling |
| `index` | `ndvi`, `ndmi` or `ndbi` |
| `min_index`, `max_index` | Inclusive selected-index range, −1 to +1 |
| `min_quality_score` | Metadata screening score minimum, 0 to 100 |
| `bbox` | `min_lon,min_lat,max_lon,max_lat` |
| `limit`, `offset` | Page size 1–500 and zero-based offset |

Bounding boxes must be ordered and lie within WGS 84 bounds.

## Analytics endpoints

- `GET /api/v1/analytics/summary`: counts, mean NDVI, cloud mean, time coverage and screening count.
- `GET /api/v1/analytics/quality`: count by metadata quality tier, mean heuristic score, high-cloud and synthetic record counts.
- `GET /api/v1/analytics/trends?site_id=...&index=ndmi&interval=monthly`: index aggregation at daily, weekly or monthly intervals.
- `GET /api/v1/analytics/alerts?index=ndvi&threshold=0.15&max_cloud_cover=35`: adjacent-observation decline screening with cloud gate.
- `GET /api/v1/analytics/compare/{site_id}`: first/latest observation and full site series.
- `GET /api/v1/analytics/sites/{site_id}?index=ndvi&interval=monthly`: site profile and selected time series.

The per-site trend includes slope per 30 days, R² and a direction label when enough distinct dates exist. It is a descriptive linear fit, not a forecast.

## Import and export formats

- `application/json`: array or object containing an `observations` array.
- `application/geo+json`: GeoJSON FeatureCollection of Point features. Coordinates are [longitude, latitude]; spectral and site fields belong in feature properties.
- `text/csv`: UTF-8 CSV with headers matching observation fields.

Imports are limited to 5,000 rows and the configured byte limit (1 KiB–50 MiB). The complete batch is validated before it is persisted. Existing IDs are counted as skipped duplicates; repeated IDs inside the same new batch are rejected.

Exports:
- `GET /api/v1/export.csv`: source observations, all spectral indices and metadata-quality fields. Untrusted text beginning with spreadsheet formula characters is neutralized.
- `GET /api/v1/export.geojson`: RFC 7946-compatible WGS 84 Point FeatureCollection with enriched properties.

## Quality interpretation

The metadata score is a transparent heuristic based on cloud-cover percentage and whether sensor metadata is specified. Flags record high cloud, very high cloud, unspecified sensor and synthetic demonstration provenance. It is not a satellite product quality band, does not evaluate individual pixels and does not replace analyst QA.

Change signals compare adjacent site observations after applying the configured maximum-cloud gate. They are prioritization candidates only.


## Audit operations

- `GET /api/v1/audit/events?limit=100&offset=0`: return newest-first audit events. The optional `action` parameter applies a case-insensitive exact action filter. Page size is limited to 1–500.
- `GET /api/v1/audit/verify`: verify every JSONL event, previous-hash link and SHA-256 event digest. The response reports `valid`, `event_count`, `last_event_hash` and an error code when verification fails.

Successful create, import and delete operations are recorded after the observation-store write succeeds. Events contain operation metadata and aggregate import counts, not bearer-token values or full observation payloads.

The audit log is written to `audit.jsonl` in the same directory as `EON_DATA_PATH`. A detected chain failure prevents further appends and event listing; use the verify endpoint and preserve the original file for investigation. Since the observation store and audit file are separate files, they do not share a cross-file transaction. An audit write failure can be returned after the observation write has already persisted; verify the store and audit file before retrying a request that returned HTTP 503.

The hash chain is tamper-evident, not a digital signature or write-once storage. It detects changed, removed, reordered or malformed events when checked, but cannot prevent a privileged administrator from rewriting the complete file and rebuilding its hashes. The current lock is process-local and the JSONL adapter is intended for one application process.


Before create, import or delete operations are attempted, EON verifies the current audit chain. If it is already invalid or unreadable, the request is rejected with HTTP 503 before the observation store is mutated. This preflight check prevents knowingly writing new records against a corrupted audit history. A filesystem failure occurring after preflight but during audit append can still occur after the observation store write, because the two files are not a cross-file transaction.
