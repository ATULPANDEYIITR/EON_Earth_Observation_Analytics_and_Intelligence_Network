# EON observability guide

## Request correlation

EON accepts a caller-provided `X-Request-ID` only when it is 1–64 characters and contains ASCII letters, digits, periods, underscores or hyphens. Missing or invalid values are replaced with a random 32-character hexadecimal identifier.

The identifier is returned in the `X-Request-ID` response header and placed in a context variable for application components that need to correlate their own log messages. The response also exposes application processing time through `Server-Timing: app;dur=...`.

## Access event format

The `eon.access` logger emits one JSON event for each completed HTTP request:

| Field | Meaning |
|---|---|
| `event` | Stable event name, currently `http_request_completed` |
| `request_id` | Correlation identifier |
| `method` | HTTP method |
| `path` | URL path without query parameters |
| `status_code` | HTTP response status |
| `duration_ms` | Application processing time in milliseconds |

The event is deliberately allowlisted. It does not contain query parameters, request or response bodies, authorization headers, cookies, client IP addresses or arbitrary request headers. Do not add sensitive fields to access events without a separate privacy and security review.

The logger uses Python's standard logging configuration. Configure handlers and log destinations in the deployment environment rather than writing log files inside the read-only application container.

## Current limits

This implementation provides request correlation and structured local access events. It does not provide distributed tracing, OpenTelemetry export, a metrics backend, log retention, central aggregation or alerting. Those capabilities should be added with an explicit deployment and data-retention design.

## Health probes

- `GET /api/v1/health/live` is a process liveness check. It deliberately does not depend on the data store.
- `GET /api/v1/health/ready` checks that the persisted observation file can be opened for reading and that the parent directory supports temporary-file creation, write, flush, fsync and cleanup.

Readiness returns HTTP 200 with `status=ready` when both checks pass. It returns HTTP 503 with `status=not_ready` and per-check Boolean results when either check fails. It does not expose local paths or file contents. The temporary probe is automatically removed and does not alter observations.

The original `GET /api/v1/health` endpoint remains available for compatibility. Dockerfile and Compose health checks use the readiness endpoint so a responsive process with unavailable persistence is not reported as healthy.
