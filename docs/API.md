# EON API reference

The application publishes an OpenAPI contract at `/api/openapi.json`, Swagger UI at `/api/docs`, and ReDoc at `/api/redoc`.

## Responses and error handling
- Invalid model or query parameters: HTTP 422.
- Unknown observation/site: HTTP 404.
- Duplicate record ID on create: HTTP 409.
- Duplicate IDs inside one import batch: HTTP 400; the batch is not partially written.
- Unsupported media type, malformed JSON/CSV/GeoJSON: HTTP 400.
- Payload above the configured byte ceiling: HTTP 413.
- Write request with an absent/incorrect token when configured: HTTP 401.

## Observation schema
The required fields are `site_id`, `site_name`, `region`, timezone-aware `acquired_at`, `lat`, `lon`, `red`, `nir` and `swir1`. Coordinates are WGS 84 degrees (latitude −90 to 90, longitude −180 to 180). Reflectance values are finite fractions from 0 to 1. Cloud cover is a percentage from 0 to 100. Extra fields are forbidden.

## Filters and pagination
`GET /api/v1/observations` accepts `region`, `site_id`, `sensor`, `q`, `from_date`, `to_date`, `max_cloud_cover`, `limit` (1–500) and `offset` (0+). Results return `items`, `total`, `limit` and `offset`.

## Import formats
- `application/json`: array or object containing an `observations` array.
- `application/geo+json`: GeoJSON FeatureCollection of Point features. Coordinates are [longitude, latitude]; spectral/site fields belong in feature properties.
- `text/csv`: UTF-8 CSV with headers matching the observation fields.

The import response includes created count, skipped duplicate count, total received and a message. Provide `Authorization: Bearer <token>` for write endpoints when a token is configured.
