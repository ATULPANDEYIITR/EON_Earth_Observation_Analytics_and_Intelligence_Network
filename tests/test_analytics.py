from datetime import timedelta

from src.eon.analytics import (
    change_alerts,
    enrich_observation,
    quality_assessment,
    quality_summary,
    site_summaries,
    spectral_indices,
    summarize,
    trends,
)


def test_spectral_indices(observation):
    assert spectral_indices(observation) == {"ndvi": .7143, "ndmi": .4118, "ndbi": -.4118}


def test_zero_denominator_is_unavailable(observation):
    item = observation.model_copy(update={"nir": 0, "red": 0, "swir1": 0})
    assert spectral_indices(item) == {"ndvi": None, "ndmi": None, "ndbi": None}
    assert enrich_observation(item)["vegetation_status"] == "unavailable"


def test_summary_handles_empty_records():
    result = summarize([])
    assert result["observation_count"] == 0
    assert result["mean_ndvi"] is None


def test_temporal_change_signal(observation):
    baseline = observation.model_copy(
        update={
            "id": "baseline",
            "acquired_at": observation.acquired_at - timedelta(days=30),
            "nir": .7,
            "red": .1,
        }
    )
    current = observation.model_copy(update={"id": "current", "nir": .35, "red": .25})
    alerts = change_alerts([current, baseline])
    assert len(alerts) == 1
    assert alerts[0]["severity"] == "high"


def test_cloud_gate_excludes_low_quality_pair(observation):
    baseline = observation.model_copy(
        update={
            "id": "baseline-cloud",
            "acquired_at": observation.acquired_at - timedelta(days=30),
            "nir": .7,
            "red": .1,
            "cloud_cover_pct": 10,
        }
    )
    current = observation.model_copy(
        update={"id": "current-cloud", "nir": .3, "red": .3, "cloud_cover_pct": 80}
    )
    assert change_alerts([baseline, current], max_cloud_cover=50) == []


def test_site_and_trend_summaries(observation):
    assert site_summaries([observation])[0]["observation_count"] == 1
    assert trends([observation])[0]["sample_count"] == 1


def test_quality_assessment_flags_cloud_and_synthetic_provenance(observation):
    item = observation.model_copy(
        update={"cloud_cover_pct": 65, "source": "EON synthetic test"}
    )
    quality = quality_assessment(item)
    assert quality["quality_tier"] == "review"
    assert "very_high_cloud_cover" in quality["quality_flags"]
    assert "synthetic_demonstration" in quality["quality_flags"]


def test_quality_summary_counts_tiers(observation):
    result = quality_summary([observation])
    assert result["observation_count"] == 1
    assert sum(result["quality_tiers"].values()) == 1


def test_weekly_trends_and_linear_slope(observation):
    second = observation.model_copy(
        update={
            "id": "trend-2",
            "acquired_at": observation.acquired_at + timedelta(days=30),
            "nir": .4,
            "red": .2,
        }
    )
    weekly = trends([observation, second], index="ndmi", interval="weekly")
    assert len(weekly) == 2
    site = site_summaries([observation, second])[0]
    assert site["ndvi_trend"]["direction"] == "decreasing"

def test_other_index_alert_handles_unavailable_ndvi(observation):
    baseline = observation.model_copy(
        update={
            "id": "ndmi-baseline",
            "nir": .2,
            "red": .2,
            "swir1": .5,
            "cloud_cover_pct": 5,
        }
    )
    current = observation.model_copy(
        update={
            "id": "ndmi-current",
            "nir": 0,
            "red": 0,
            "swir1": .4,
            "cloud_cover_pct": 5,
        }
    )
    alerts = change_alerts([baseline, current], index="ndmi")
    assert len(alerts) == 1
    assert alerts[0]["delta_ndvi"] is None
