import pytest
from pydantic import ValidationError

from src.eon.models import Observation


def test_coordinates_and_bands_are_bounded(observation):
    payload = observation.model_dump()
    payload["lat"] = 91
    with pytest.raises(ValidationError):
        Observation.model_validate(payload)
    payload["lat"] = 20
    payload["nir"] = 1.2
    with pytest.raises(ValidationError):
        Observation.model_validate(payload)


def test_timezone_required():
    with pytest.raises(ValidationError):
        Observation(
            id="bad-001", site_id="TEST", site_name="Test Site", region="Test",
            acquired_at="2026-10-15T10:30:00", lat=0, lon=0, red=.1, nir=.5, swir1=.2,
        )


def test_reflectance_rejects_non_finite(observation):
    payload = observation.model_dump()
    payload["nir"] = float("nan")
    with pytest.raises(ValidationError):
        Observation.model_validate(payload)
