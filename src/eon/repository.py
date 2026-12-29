"""Small, atomic JSON repository suitable for a single-node deployment."""

from __future__ import annotations

import json
import os
import tempfile
from collections.abc import Iterable
from pathlib import Path
from threading import RLock

from .demo import demo_observations
from .models import Observation


class ObservationStore:
    """Thread-safe JSON store with atomic replacement on every write.

    For multi-worker or multi-node deployments, replace this adapter with a
    transactional database implementation; the API and analytics layers are
    intentionally independent of the persistence mechanism.
    """

    def __init__(self, path: Path, seed_data: bool = True) -> None:
        self.path = Path(path)
        self._lock = RLock()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if self.path.exists():
            self._items = self._read()
        else:
            self._items = demo_observations() if seed_data else []
            self._write()

    def _read(self) -> list[Observation]:
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(raw, list):
                raise TypeError("data file root must be a JSON array")
            return [Observation.model_validate(row) for row in raw]
        except (OSError, json.JSONDecodeError, ValueError, TypeError) as exc:
            raise RuntimeError(f"Unable to load observation data from {self.path}: {exc}") from exc

    def _write(self) -> None:
        payload = json.dumps(
            [item.model_dump(mode="json") for item in self._items],
            indent=2, ensure_ascii=False,
        )
        file_descriptor, temporary_name = tempfile.mkstemp(
            prefix=".eon-", suffix=".tmp", dir=self.path.parent
        )
        try:
            with os.fdopen(file_descriptor, "w", encoding="utf-8") as handle:
                handle.write(payload)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary_name, self.path)
        except Exception:
            try:
                os.unlink(temporary_name)
            except OSError:
                pass
            raise

    def readiness(self) -> dict[str, bool]:
        """Check persisted data readability and the ability to create durable temp files."""
        with self._lock:
            observation_file_readable = False
            try:
                with self.path.open("rb") as handle:
                    handle.read(1)
                observation_file_readable = True
            except OSError:
                pass

            storage_directory_writable = False
            try:
                with tempfile.TemporaryFile(prefix=".eon-ready-", dir=self.path.parent) as probe:
                    probe.write(b"eon")
                    probe.flush()
                    os.fsync(probe.fileno())
                storage_directory_writable = True
            except OSError:
                pass

        return {
            "observation_file_readable": observation_file_readable,
            "storage_directory_writable": storage_directory_writable,
        }

    def list(self) -> list[Observation]:
        with self._lock:
            return list(self._items)

    def get(self, observation_id: str) -> Observation | None:
        with self._lock:
            return next((item for item in self._items if item.id == observation_id), None)

    def add_many(self, observations: Iterable[Observation]) -> tuple[int, int]:
        received = list(observations)
        with self._lock:
            known = {item.id for item in self._items}
            created = [item for item in received if item.id not in known]
            if len({item.id for item in created}) != len(created):
                raise ValueError("import contains duplicate observation IDs")
            self._items.extend(created)
            if created:
                try:
                    self._write()
                except Exception:
                    del self._items[-len(created):]
                    raise
            return len(created), len(received) - len(created)

    def delete(self, observation_id: str) -> bool:
        with self._lock:
            for index, item in enumerate(self._items):
                if item.id == observation_id:
                    removed = self._items.pop(index)
                    try:
                        self._write()
                    except Exception:
                        self._items.insert(index, removed)
                        raise
                    return True
            return False
