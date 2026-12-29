# EON API reference

The application publishes an OpenAPI contract at `/api/openapi.json`, Swagger UI at `/api/docs`, and ReDoc at `/api/redoc`.

## Authentication

Set `EON_API_TOKEN` to a secret of at least 24 characters to protect create, import and delete endpoints. Production mode (`EON_ENV=production`) refuses to start without this token. Pass it as `Authorization: Bearer <token>`. Read endpoints remain available without a token.

## Health probes

- `GET /api/v1/health`: backward-compatible liveness response.
- `GET /api/v1/health/live`: confirms that the application process responds; it does not inspect persistence.
- `GET /api/v1/health/ready`: checks that the observation file is readable and that its parent directory can create, flush and remove a temporary file. It returns HTTP 200 when both checks pass and HTTP 503 otherwise. The response exposes Boolean check results, not filesystem paths.

Dockerfile and Compose health checks use the readiness endpoint. Use the liveness endpoint for process supervision and readiness for traffic admission.

## Request correlation and access telemetry

Every HTTP response includes an `X-Request-ID` response header. A caller-supplied value is accepted only when it contains 1–64 ASCII letters, digits, periods, underscores or hyphens; otherwise EON generates a new identifier. The same identifier is attached to the request context for application logs.

EON emits one structured JSON access event through the `eon.access` Python logger for each request. Events include the request ID, HTTP method, URL path, response status and duration. Query strings, request/response bodies, authorization headers, cookies and client IP addresses are deliberately excluded. Responses also include a `Server-Timing` header with application duration.

This is local application logging and request correlation, not distributed tracing or a metrics backend. See [the observability guide](OBSERVABILITY.md).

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

Imports are limited to 5,000 rows and the configured byte limit (1 KiB–50 MiB). CSV headers must be non-empty and unique, and each row must match its header width. GeoJSON imports accept Point features only, with exactly two finite numeric coordinates in longitude/latitude order and object-or-null properties. The complete batch is validated before it is persisted. Existing IDs are counted as skipped duplicates; repeated IDs inside the same new batch are rejected.

Exports:
- `GET /api/v1/export.csv`: source observations, all spectral indices and metadata-quality fields. Untrusted text beginning with spreadsheet formula characters is neutralized.
- `GET /api/v1/export.geojson`: RFC 7946-compatible WGS 84 Point FeatureCollection with enriched properties.

## Quality interpretation

The metadata score is a transparent heuristic based on cloud-cover percentage and whether sensor metadata is specified. Flags record high cloud, very high cloud, unspecified sensor and synthetic demonstration provenance. It is not a satellite product quality band, does not evaluate individual pixels and does not replace analyst QA.

Change signals compare adjacent site observations after applying the configured maximum-cloud gate. They are prioritization candidates only.
