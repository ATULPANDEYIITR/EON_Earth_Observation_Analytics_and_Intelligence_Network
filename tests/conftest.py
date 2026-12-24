from datetime import datetime, timezone

import pytest

from src.eon.models import Observation


@pytest.fixture
def observation():
    return Observation(
        id="test-observation-001", site_id="TEST-01", site_name="Test Wetland",
        region="South Asia", sensor="Sentinel-2",
        acquired_at=datetime(2026, 10, 15, 10, 30, tzinfo=timezone.utc),
        lat=22.57, lon=88.36, cloud_cover_pct=10, blue=.05, red=.1,
        nir=.6, swir1=.25, source="test fixture",
    )
