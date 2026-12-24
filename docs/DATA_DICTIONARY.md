# Data dictionary

EON stores point-level observations rather than source raster scenes. The upstream processing workflow selects or aggregates pixels and supplies compatible reflectance values.

| Field | Meaning | Units / range |
|---|---|---|
| `id` | Unique observation key | 3–64 chars |
| `site_id` | Stable temporal grouping key | 2–64 chars |
| `site_name` | Display label | 2–120 chars |
| `region` | Analyst-defined grouping | 2–120 chars |
| `sensor` | Instrument/source | Text |
| `acquired_at` | Acquisition time | ISO 8601 with offset |
| `lat`, `lon` | WGS 84 position | Degrees |
| `blue`, `red`, `nir`, `swir1` | Reflectance bands | Finite fractions 0–1 |
| `cloud_cover_pct` | Cloud cover estimate | Percent 0–100 |
| `source` | Processing provenance | Text |
| `ndvi`, `ndmi`, `ndbi` | Derived indices | Unitless −1…+1 where defined |

The service does not infer sensor band mappings, rescale integer digital numbers, or perform atmospheric/topographic correction. Comparisons require consistent input processing.
