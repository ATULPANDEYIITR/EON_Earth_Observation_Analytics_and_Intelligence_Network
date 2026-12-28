"""Append-only, hash-chained audit events for EON write operations."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
from datetime import UTC, datetime
from pathlib import Path
from threading import RLock
from typing import Any
from uuid import uuid4

GENESIS_HASH = "0" * 64


class AuditIntegrityError(RuntimeError):
    """Raised when an audit log cannot be safely extended or read."""


class AuditLog:
    """Single-process append-only JSONL event log with a verifiable hash chain.

    The chain detects accidental or unauthorised edits to existing records. It is
    not a digital signature and does not protect against an administrator who can
    rewrite both the file and all subsequent hashes. The file is intended to live
    beside the observation store in the persistent application data volume.
    """

    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = RLock()

    @staticmethod
    def _digest(payload: dict[str, Any]) -> str:
        canonical = json.dumps(
            payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False
        ).encode("utf-8")
        return hashlib.sha256(canonical).hexdigest()

    def _load(self) -> tuple[list[dict[str, Any]], str, str | None]:
        if not self.path.exists():
            return [], GENESIS_HASH, None
        try:
            lines = self.path.read_text(encoding="utf-8").splitlines()
        except OSError as exc:
            return [], GENESIS_HASH, f"unreadable_log: {type(exc).__name__}"

        events: list[dict[str, Any]] = []
        previous_hash = GENESIS_HASH
        for line_number, line in enumerate(lines, start=1):
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                return events, previous_hash, f"invalid_json_at_line_{line_number}"
            if not isinstance(event, dict):
                return events, previous_hash, f"invalid_event_at_line_{line_number}"

            supplied_hash = event.get("event_hash")
            if event.get("previous_hash") != previous_hash:
                return events, previous_hash, f"broken_chain_at_line_{line_number}"
            unsigned = {key: value for key, value in event.items() if key != "event_hash"}
            expected_hash = self._digest(unsigned)
            if not isinstance(supplied_hash, str) or not hmac.compare_digest(
                supplied_hash, expected_hash
            ):
                return events, previous_hash, f"hash_mismatch_at_line_{line_number}"

            events.append(event)
            previous_hash = supplied_hash
        return events, previous_hash, None

    def verify(self) -> dict[str, Any]:
        """Return chain integrity status without exposing event payloads."""
        with self._lock:
            events, last_hash, error = self._load()
        return {
            "valid": error is None,
            "event_count": len(events),
            "last_event_hash": last_hash,
            "error": error,
        }

    def append(
        self,
        *,
        action: str,
        resource_type: str,
        resource_id: str,
        actor: str,
        details: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Append an event after its corresponding application write succeeds."""
        with self._lock:
            _events, previous_hash, error = self._load()
            if error is not None:
                raise AuditIntegrityError(error)

            event: dict[str, Any] = {
                "event_id": uuid4().hex,
                "occurred_at": datetime.now(UTC).isoformat(),
                "action": action,
                "resource_type": resource_type,
                "resource_id": resource_id,
                "actor": actor,
                "details": details or {},
                "previous_hash": previous_hash,
            }
            event["event_hash"] = self._digest(event)
            serialized = json.dumps(
                event, ensure_ascii=False, separators=(",", ":"), sort_keys=True
            )
            try:
                with self.path.open("a", encoding="utf-8", newline="\n") as handle:
                    handle.write(serialized + "\n")
                    handle.flush()
                    os.fsync(handle.fileno())
            except OSError as exc:
                raise AuditIntegrityError("audit_log_write_failed") from exc
            return event

    def list_events(
        self, *, limit: int = 100, offset: int = 0, action: str | None = None
    ) -> list[dict[str, Any]]:
        """Return newest-first events after verifying the complete chain."""
        if not 1 <= limit <= 500 or offset < 0:
            raise ValueError("limit must be 1..500 and offset must be non-negative")
        with self._lock:
            events, _last_hash, error = self._load()
            if error is not None:
                raise AuditIntegrityError(error)
        if action:
            selected = [event for event in events if event["action"].casefold() == action.casefold()]
        else:
            selected = events
        selected.reverse()
        return selected[offset : offset + limit]
