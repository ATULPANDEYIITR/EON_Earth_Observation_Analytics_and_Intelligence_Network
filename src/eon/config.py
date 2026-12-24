"""Environment-backed application settings without extra dependencies."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _load_dotenv(path: Path) -> None:
    """Load simple KEY=VALUE settings without executing shell syntax.

    Existing process environment always wins. Variable expansion and command
    substitution are intentionally unsupported.
    """
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except FileNotFoundError:
        return
    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if stripped.startswith("export "):
            stripped = stripped[7:].lstrip()
        key, separator, value = stripped.partition("=")
        key = key.strip()
        if not separator or not key or not key.replace("_", "").isalnum():
            continue
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
            value = value[1:-1]
        os.environ.setdefault(key, value)


def _as_bool(value: str | None, default: bool) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    data_path: Path
    api_token: str | None
    environment: str
    seed_demo_data: bool
    max_import_bytes: int

    @classmethod
    def from_environment(cls) -> "Settings":
        _load_dotenv(PROJECT_ROOT / ".env")
        raw_limit = os.getenv("EON_MAX_IMPORT_BYTES", str(5 * 1024 * 1024))
        try:
            max_import_bytes = int(raw_limit)
        except ValueError as exc:
            raise ValueError("EON_MAX_IMPORT_BYTES must be an integer") from exc
        if not 1_024 <= max_import_bytes <= 50 * 1024 * 1024:
            raise ValueError("EON_MAX_IMPORT_BYTES must be between 1024 and 52428800")
        configured_path = os.getenv("EON_DATA_PATH", str(PROJECT_ROOT / ".data" / "observations.json"))
        token = os.getenv("EON_API_TOKEN") or None
        if token is not None and len(token) < 24:
            raise ValueError("EON_API_TOKEN must contain at least 24 characters")
        return cls(
            data_path=Path(configured_path).expanduser(),
            api_token=token,
            environment=os.getenv("EON_ENV", "development").strip().lower(),
            seed_demo_data=_as_bool(os.getenv("EON_SEED_DEMO_DATA"), True),
            max_import_bytes=max_import_bytes,
        )
