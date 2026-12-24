"""Transparent spectral-index analytics and temporal change screening."""
from __future__ import annotations

from collections import defaultdict
from datetime import date
from statistics import fmean
from typing import Any, Iterable

from .models import Observation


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


def enrich_observation(observation: Observation) -> dict[str, Any]:
    payload = observation.model_dump(mode="json")
    indices = spectral_indices(observation)
    ndvi = indices["ndvi"]
    status = "unavailable" if ndvi is None else (
        "dense" if ndvi >= .6 else "moderate" if ndvi >= .3 else "sparse" if ndvi >= .1 else "low"
    )
    payload.update(indices)
    payload["vegetation_status"] = status
    return payload


def summarize(observations: Iterable[Observation]) -> dict[str, Any]:
    records = list(observations)
    ndvi = [v for item in records if (v := spectral_indices(item)["ndvi"]) is not None]
    dates = [item.acquired_at.date().isoformat() for item in records]
    return {
        "observation_count": len(records),
        "site_count": len({item.site_id for item in records}),
        "region_count": len({item.region for item in records}),
        "mean_ndvi": round(fmean(ndvi), 4) if ndvi else None,
        "mean_cloud_cover_pct": round(fmean(item.cloud_cover_pct for item in records), 2) if records else None,
        "date_start": min(dates) if dates else None,
        "date_end": max(dates) if dates else None,
        "low_vegetation_count": sum(v is not None and v < .1 for v in (spectral_indices(item)["ndvi"] for item in records)),
        "data_quality_note": "Indices use supplied reflectance; atmospheric correction is not performed.",
    }


def site_summaries(observations: Iterable[Observation]) -> list[dict[str, Any]]:
    grouped: dict[str, list[Observation]] = defaultdict(list)
    for item in observations:
        grouped[item.site_id].append(item)
    output = []
    for site_id, items in grouped.items():
        items.sort(key=lambda item: item.acquired_at)
        values = [v for item in items if (v := spectral_indices(item)["ndvi"]) is not None]
        latest = items[-1]
        output.append({
            "site_id": site_id, "site_name": latest.site_name, "region": latest.region,
            "latitude": latest.lat, "longitude": latest.lon, "observation_count": len(items),
            "latest_acquired_at": latest.acquired_at.isoformat(),
            "latest_ndvi": values[-1] if values else None,
            "mean_ndvi": round(fmean(values), 4) if values else None,
            "latest_cloud_cover_pct": latest.cloud_cover_pct,
        })
    return sorted(output, key=lambda row: row["site_name"].casefold())


def trends(observations: Iterable[Observation], site_id: str | None = None) -> list[dict[str, Any]]:
    grouped: dict[date, list[float]] = defaultdict(list)
    for item in observations:
        if site_id and item.site_id.casefold() != site_id.casefold():
            continue
        value = spectral_indices(item)["ndvi"]
        if value is not None:
            grouped[item.acquired_at.date()].append(value)
    return [
        {"date": day.isoformat(), "mean_ndvi": round(fmean(values), 4), "sample_count": len(values)}
        for day, values in sorted(grouped.items())
    ]


def change_alerts(observations: Iterable[Observation], threshold: float = .15) -> list[dict[str, Any]]:
    """Flag drops between observations; output is a screening aid, not a diagnosis."""
    grouped: dict[str, list[Observation]] = defaultdict(list)
    for item in observations:
        grouped[item.site_id].append(item)
    alerts = []
    for site_id, items in grouped.items():
        items.sort(key=lambda item: item.acquired_at)
        for before, after in zip(items, items[1:]):
            baseline = spectral_indices(before)["ndvi"]
            current = spectral_indices(after)["ndvi"]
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
                    "baseline_ndvi": baseline, "current_ndvi": current, "delta_ndvi": delta,
                    "severity": "high" if delta <= -.25 and cloud <= 35 else "medium",
                    "max_cloud_cover_pct": cloud,
                    "confidence": "lower" if cloud > 35 else "screening",
                    "type": "vegetation_change_screening",
                    "message": "NDVI decreased materially. Review source imagery and quality flags before action.",
                })
    return sorted(alerts, key=lambda row: (row["observed_at"], row["severity"] == "high"), reverse=True)
