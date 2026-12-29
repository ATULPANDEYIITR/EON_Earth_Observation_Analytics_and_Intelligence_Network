"""Request correlation and privacy-conscious HTTP access telemetry."""

from __future__ import annotations

import json
import logging
import re
from contextvars import ContextVar
from uuid import uuid4

REQUEST_ID_HEADER = "X-Request-ID"
_REQUEST_ID_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}\Z")
_ACCESS_LOGGER = logging.getLogger("eon.access")

request_id_context: ContextVar[str | None] = ContextVar("eon_request_id", default=None)


def resolve_request_id(candidate: str | None) -> str:
    """Accept a bounded opaque request ID or generate a safe replacement."""
    value = candidate.strip() if candidate else ""
    if _REQUEST_ID_PATTERN.fullmatch(value):
        return value
    return uuid4().hex


def log_access_event(
    *,
    request_id: str,
    method: str,
    path: str,
    status_code: int,
    duration_ms: float,
) -> None:
    """Emit an allowlisted JSON event without request data or credentials."""
    event = {
        "event": "http_request_completed",
        "request_id": request_id,
        "method": method,
        "path": path,
        "status_code": status_code,
        "duration_ms": round(max(0.0, duration_ms), 2),
    }
    _ACCESS_LOGGER.info(json.dumps(event, separators=(",", ":"), sort_keys=True))
