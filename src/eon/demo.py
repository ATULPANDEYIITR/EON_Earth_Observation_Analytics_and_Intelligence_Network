"""Synthetic, deterministic observations used only for first-run exploration."""

from datetime import datetime, timezone

from .models import Observation


def demo_observations() -> list[Observation]:
    rows = [
        ("SUND-01", "Sundarbans Delta", "South Asia", "Sentinel-2", 21.95, 89.18, "2026-08-12", .10, .62, .24, 8),
        ("SUND-01", "Sundarbans Delta", "South Asia", "Sentinel-2", 21.95, 89.18, "2026-09-11", .12, .58, .26, 11),
        ("SUND-01", "Sundarbans Delta", "South Asia", "Sentinel-2", 21.95, 89.18, "2026-10-11", .20, .43, .34, 16),
        ("CENT-02", "Central Plateau", "South Asia", "Landsat 9", 20.20, 78.90, "2026-08-16", .16, .46, .29, 6),
        ("CENT-02", "Central Plateau", "South Asia", "Landsat 9", 20.20, 78.90, "2026-09-15", .17, .45, .30, 9),
        ("CENT-02", "Central Plateau", "South Asia", "Landsat 9", 20.20, 78.90, "2026-10-15", .18, .43, .31, 7),
        ("AMAZ-03", "Amazon Basin", "South America", "Sentinel-2", -3.12, -60.02, "2026-08-19", .08, .68, .22, 19),
        ("AMAZ-03", "Amazon Basin", "South America", "Sentinel-2", -3.12, -60.02, "2026-09-18", .09, .66, .23, 22),
        ("AMAZ-03", "Amazon Basin", "South America", "Sentinel-2", -3.12, -60.02, "2026-10-18", .09, .65, .23, 15),
        ("CALI-04", "Central Valley", "North America", "Landsat 9", 36.75, -119.77, "2026-08-21", .14, .40, .33, 3),
        ("CALI-04", "Central Valley", "North America", "Landsat 9", 36.75, -119.77, "2026-09-20", .15, .38, .34, 4),
        ("CALI-04", "Central Valley", "North America", "Landsat 9", 36.75, -119.77, "2026-10-20", .16, .36, .35, 5),
    ]
    return [
        Observation(
            id=f"demo-{index:03d}", site_id=site_id, site_name=site_name,
            region=region, sensor=sensor,
            acquired_at=datetime.fromisoformat(f"{acquired}T10:30:00+00:00").astimezone(timezone.utc),
            lat=lat, lon=lon, red=red, nir=nir, swir1=swir,
            blue=round(red * .55, 4), cloud_cover_pct=cloud,
            source="EON synthetic demonstration dataset",
        )
        for index, (site_id, site_name, region, sensor, lat, lon, acquired, red, nir, swir, cloud) in enumerate(rows, start=1)
    ]
