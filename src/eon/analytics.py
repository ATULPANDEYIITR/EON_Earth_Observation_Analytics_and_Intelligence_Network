"""Quality-aware spectral analytics and temporal screening."""
from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable
from datetime import date, timedelta
from itertools import pairwise
from statistics import fmean
from typing import Any

from .models import Observation

INDEX_NAMES = ("ndvi", "ndmi", "ndbi")


def _normalized_difference(a: float, b: float) -> float | None:
    denominator = a + b
    if abs(denominator) < 1e-12:
        return None
    return round((a - b) / denominator, 4)


def spectral_indices(observation: Observation) -> dict[str, float | None]:
    """Return NDVI, NDMI and NDBI from compatible reflectance fractions."""
    return {
        "ndvi": _normalized_difference(observation.nir, observation.red),
        "ndmi": _normalized_difference(observation.nir, observation.swir1),
        "ndbi": _normalized_difference(observation.swir1, observation.nir),
    }


def index_value(observation: Observation, index: str = "ndvi") -> float | None:
    """Read one supported index or raise for an unknown index name."""
    key = index.casefold()
    if key not in INDEX_NAMES:
        raise ValueError(f"Unsupported index: {index}. Choose NDVI, NDMI or NDBI.")
    return spectral_indices(observation)[key]


def quality_assessment(observation: Observation) -> dict[str, Any]:
    """Estimate metadata screening quality; this is not a pixel-quality product."""
    flags: list[str] = []
    cloud = observation.cloud_cover_pct
    sensor = observation.sensor.strip().casefold()
    source = observation.source.strip().casefold()

    if cloud >= 60:
        flags.append("very_high_cloud_cover")
    elif cloud >= 30:
        flags.append("high_cloud_cover")
    if sensor in {"", "unspecified", "unknown"}:
        flags.append("sensor_unspecified")
    if source.startswith("eon synthetic"):
        flags.append("synthetic_demonstration")

    score = max(0.0, 100.0 - cloud * 0.75)
    if "sensor_unspecified" in flags:
        score -= 10.0
    score = round(max(0.0, score), 1)
    tier = "review" if score < 55 else "caution" if score < 78 else "usable"
    return {
        "metadata_quality_score": score,
        "quality_tier": tier,
        "quality_flags": flags,
        "quality_method": "Heuristic metadata screen using cloud cover and sensor metadata; not calibrated.",
    }


def enrich_observation(observation: Observation) -> dict[str, Any]:
    payload = observation.model_dump(mode="json")
    indices = spectral_indices(observation)
    ndvi = indices["ndvi"]
    status = "unavailable" if ndvi is None else (
        "dense" if ndvi >= .6 else "moderate" if ndvi >= .3 else "sparse" if ndvi >= .1 else "low"
    )
    payload.update(indices)
    payload["vegetation_status"] = status
    payload.update(quality_assessment(observation))
    return payload


def summarize(observations: Iterable[Observation]) -> dict[str, Any]:
    records = list(observations)
    ndvi = [v for item in records if (v := index_value(item, "ndvi")) is not None]
    dates = [item.acquired_at.date().isoformat() for item in records]
    return {
        "observation_count": len(records),
        "site_count": len({item.site_id for item in records}),
        "region_count": len({item.region for item in records}),
        "mean_ndvi": round(fmean(ndvi), 4) if ndvi else None,
        "mean_cloud_cover_pct": round(fmean(item.cloud_cover_pct for item in records), 2)
        if records else None,
        "date_start": min(dates) if dates else None,
        "date_end": max(dates) if dates else None,
        "low_vegetation_count": sum(v is not None and v < .1 for v in ndvi),
        "data_quality_note": "Indices use supplied reflectance; atmospheric correction is not performed.",
    }


def quality_summary(observations: Iterable[Observation]) -> dict[str, Any]:
    records = list(observations)
    assessments = [quality_assessment(item) for item in records]
    tiers = {tier: sum(row["quality_tier"] == tier for row in assessments)
             for tier in ("usable", "caution", "review")}
    return {
        "observation_count": len(records),
        "mean_metadata_quality_score": round(
            fmean(row["metadata_quality_score"] for row in assessments), 1
        ) if assessments else None,
        "quality_tiers": tiers,
        "high_cloud_observations": sum(item.cloud_cover_pct >= 30 for item in records),
        "synthetic_observations": sum(
            item.source.casefold().startswith("eon synthetic") for item in records
        ),
        "method_note": (
            "Metadata screening only. Cloud cover and sensor labels do not replace pixel masks, "
            "radiometric QA bands, or analyst review."
        ),
    }


def _linear_trend(points: list[tuple[date, float]], index: str) -> dict[str, Any]:
    if len(points) < 2:
        return {
            "slope_per_30_days": None, "r_squared": None,
            "direction": "insufficient_data", "sample_count": len(points), "index": index.upper(),
        }
    origin = points[0][0]
    x_values = [(day - origin).days for day, _ in points]
    y_values = [value for _, value in points]
    mean_x = fmean(x_values)
    mean_y = fmean(y_values)
    denominator = sum((x - mean_x) ** 2 for x in x_values)
    if denominator == 0:
        slope = None
        r_squared = None
        direction = "insufficient_temporal_span"
    else:
        slope_day = sum(
            (x - mean_x) * (y - mean_y) for x, y in zip(x_values, y_values, strict=True)
        ) / denominator
        slope = round(slope_day * 30, 5)
        predicted = [mean_y + slope_day * (x - mean_x) for x in x_values]
        residual = sum((actual - estimate) ** 2 for actual, estimate in zip(
            y_values, predicted, strict=True
        ))
        total = sum((actual - mean_y) ** 2 for actual in y_values)
        r_squared = round(1 - residual / total, 4) if total > 1e-12 else 1.0
        direction = "increasing" if slope >= .01 else "decreasing" if slope <= -.01 else "stable"
    return {
        "slope_per_30_days": slope, "r_squared": r_squared,
        "direction": direction, "sample_count": len(points), "index": index.upper(),
    }


def site_summaries(observations: Iterable[Observation]) -> list[dict[str, Any]]:
    grouped: dict[str, list[Observation]] = defaultdict(list)
    for item in observations:
        grouped[item.site_id].append(item)
    output = []
    for site_id, items in grouped.items():
        items.sort(key=lambda item: item.acquired_at)
        values = [v for item in items if (v := index_value(item, "ndvi")) is not None]
        latest = items[-1]
        latest_indices = spectral_indices(latest)
        output.append({
            "site_id": site_id, "site_name": latest.site_name, "region": latest.region,
            "latitude": latest.lat, "longitude": latest.lon, "observation_count": len(items),
            "latest_acquired_at": latest.acquired_at.isoformat(),
            "latest_ndvi": latest_indices["ndvi"], "latest_ndmi": latest_indices["ndmi"],
            "latest_ndbi": latest_indices["ndbi"],
            "mean_ndvi": round(fmean(values), 4) if values else None,
            "latest_cloud_cover_pct": latest.cloud_cover_pct,
            **quality_assessment(latest),
            "ndvi_trend": _linear_trend(
                [(item.acquired_at.date(), value) for item in items
                 if (value := index_value(item, "ndvi")) is not None], "ndvi"
            ),
        })
    return sorted(output, key=lambda row: row["site_name"].casefold())


def trends(
    observations: Iterable[Observation],
    site_id: str | None = None,
    index: str = "ndvi",
    interval: str = "daily",
) -> list[dict[str, Any]]:
    """Aggregate a selected index by day, week, or calendar month."""
    key = index.casefold()
    if key not in INDEX_NAMES:
        raise ValueError(f"Unsupported index: {index}. Choose NDVI, NDMI or NDBI.")
    if interval not in {"daily", "weekly", "monthly"}:
        raise ValueError("interval must be daily, weekly or monthly")
    grouped: dict[date, list[float]] = defaultdict(list)
    for item in observations:
        if site_id and item.site_id.casefold() != site_id.casefold():
            continue
        value = index_value(item, key)
        if value is None:
            continue
        day = item.acquired_at.date()
        bucket = (
            day if interval == "daily"
            else day - timedelta(days=day.weekday()) if interval == "weekly"
            else day.replace(day=1)
        )
        grouped[bucket].append(value)
    return [
        {
            "date": day.isoformat(), "index": key.upper(),
            "mean_value": round(fmean(values), 4),
            "mean_ndvi": round(fmean(values), 4) if key == "ndvi" else None,
            "sample_count": len(values),
        }
        for day, values in sorted(grouped.items())
    ]


def change_alerts(
    observations: Iterable[Observation],
    threshold: float = .15,
    index: str = "ndvi",
    max_cloud_cover: float = 50,
) -> list[dict[str, Any]]:
    """Flag declines between adjacent, cloud-screened site observations."""
    key = index.casefold()
    if key not in INDEX_NAMES:
        raise ValueError(f"Unsupported index: {index}. Choose NDVI, NDMI or NDBI.")
    grouped: dict[str, list[Observation]] = defaultdict(list)
    for item in observations:
        grouped[item.site_id].append(item)
    alerts = []
    for site_id, items in grouped.items():
        items.sort(key=lambda item: item.acquired_at)
        for before, after in pairwise(items):
            if max(before.cloud_cover_pct, after.cloud_cover_pct) > max_cloud_cover:
                continue
            baseline = index_value(before, key)
            current = index_value(after, key)
            if baseline is None or current is None:
                continue
            delta = round(current - baseline, 4)
            if delta <= -threshold:
                cloud = max(before.cloud_cover_pct, after.cloud_cover_pct)
                alerts.append({
                    "id": f"change-{before.id}-{after.id}", "site_id": site_id,
                    "site_name": after.site_name, "region": after.region,
                    "observed_at": after.acquired_at.isoformat(),
                    "baseline_at": before.acquired_at.isoformat(),
                    "index": key.upper(), "baseline_value": baseline,
                    "current_value": current, "delta": delta,
                    "baseline_ndvi": index_value(before, "ndvi"),
                    "current_ndvi": index_value(after, "ndvi"),
                    "delta_ndvi": (
                        round(index_value(after, "ndvi") - index_value(before, "ndvi"), 4)
                        if index_value(after, "ndvi") is not None
                        and index_value(before, "ndvi") is not None else None
                    ),
                    "severity": "high" if delta <= -.25 and cloud <= 35 else "medium",
                    "max_cloud_cover_pct": cloud,
                    "confidence": "screening" if cloud <= 20 else "review",
                    "type": f"{key}_change_screening",
                    "message": (
                        f"{key.upper()} decreased materially between adjacent observations. "
                        "Review source imagery, acquisition comparability and QA flags."
                    ),
                })
    return sorted(
        alerts, key=lambda row: (row["observed_at"], row["severity"] == "high"), reverse=True
    )
