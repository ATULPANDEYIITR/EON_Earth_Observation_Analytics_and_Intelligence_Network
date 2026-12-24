# Data dictionary

EON stores point-level observations rather than source raster scenes. The upstream processing workflow selects or aggregates pixels and supplies compatible reflectance values.

| Field | Meaning | Units / range |
|---|---|---|
| `id` | Unique observation key | 3–64 chars |
| `site_id` | Stable temporal grouping key | 2–64 chars |
| `site_name` | Display label | 2–120 chars |
| `region` | Analyst-defined grouping | 2–120 chars |
| `sensor` | Instrument/source label | Text |
| `acquired_at` | Acquisition time | ISO 8601 with timezone offset |
| `lat`, `lon` | WGS 84 position | Degrees |
| `blue`, `red`, `nir`, `swir1` | Reflectance bands | Finite fractions 0–1 |
| `cloud_cover_pct` | Cloud cover estimate | Percent 0–100 |
| `source` | Processing provenance | Text |
| `ndvi`, `ndmi`, `ndbi` | Derived spectral indices | Unitless −1…+1 where defined |
| `metadata_quality_score` | Metadata screening heuristic | 0–100; not calibrated pixel QA |
| `quality_tier` | Usable, caution or review category | Categorical |
| `quality_flags` | High-cloud, unspecified sensor, synthetic provenance | Array of labels |

## Derived indices

- NDVI = (NIR − Red) / (NIR + Red)
- NDMI = (NIR − SWIR1) / (NIR + SWIR1)
- NDBI = (SWIR1 − NIR) / (SWIR1 + NIR)

Zero denominators result in a null value. Index values are meaningful only when source bands, units, sensor configuration and processing methods are comparable.

## Quality metadata

The heuristic score starts at 100 and subtracts 0.75 times the cloud-cover percentage and 10 points when the sensor is unspecified. Tiers: review below 55, caution below 78, otherwise usable. Flags are retained separately. A synthetic-demonstration flag is provenance only and does not itself lower the score.

This is an intentionally limited metadata screen. It does not inspect QA rasters, cloud masks, aerosol conditions, pixel counts, geolocation residuals or atmospheric correction.
