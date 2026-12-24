"""Validated domain models for Earth-observation measurements."""

from __future__ import annotations

from datetime import datetime
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator


class Observation(BaseModel):
    """A single point observation derived from a satellite scene or sample.

    Reflectance values are unitless surface/at-sensor reflectance fractions in
    the inclusive range [0, 1]. The API deliberately does not infer units or
    silently rescale values supplied by an upstream processing pipeline.
    """

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, allow_inf_nan=False)

    id: str = Field(default_factory=lambda: f"obs-{uuid4().hex[:12]}", min_length=3, max_length=64, pattern=r"^[A-Za-z0-9][A-Za-z0-9._:-]*$")
    site_id: str = Field(min_length=2, max_length=64)
    site_name: str = Field(min_length=2, max_length=120)
    region: str = Field(min_length=2, max_length=120)
    sensor: str = Field(default="Unspecified", min_length=2, max_length=80)
    acquired_at: datetime
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    cloud_cover_pct: float = Field(default=0, ge=0, le=100)
    blue: float = Field(ge=0, le=1)
    red: float = Field(ge=0, le=1)
    nir: float = Field(ge=0, le=1)
    swir1: float = Field(ge=0, le=1)
    source: str = Field(default="operator-import", min_length=2, max_length=160)

    @field_validator("acquired_at")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("acquired_at must include a timezone offset, for example Z or +00:00")
        return value


class ObservationCreate(Observation):
    """Explicit write model retained as a stable API extension point."""


class ImportResult(BaseModel):
    created: int
    skipped_duplicates: int
    total_received: int
    message: str
