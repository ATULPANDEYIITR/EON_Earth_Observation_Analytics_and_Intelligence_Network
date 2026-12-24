from datetime import timedelta

from src.eon.analytics import change_alerts, enrich_observation, site_summaries, spectral_indices, summarize, trends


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
    baseline = observation.model_copy(update={"id": "baseline", "acquired_at": observation.acquired_at - timedelta(days=30), "nir": .7, "red": .1})
    current = observation.model_copy(update={"id": "current", "nir": .35, "red": .25})
    alerts = change_alerts([current, baseline])
    assert len(alerts) == 1
    assert alerts[0]["severity"] == "high"


def test_site_and_trend_summaries(observation):
    assert site_summaries([observation])[0]["observation_count"] == 1
    assert trends([observation])[0]["sample_count"] == 1
