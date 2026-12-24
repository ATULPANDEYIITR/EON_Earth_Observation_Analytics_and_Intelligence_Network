# Changelog

All notable changes to EON are recorded here.

## [1.0.0] - 2026-12-24

### Added

- Earth-observation dashboard for spatial coverage, data catalogue, change screening, and ingestion.
- Validated observations with WGS 84 coordinate bounds, timezone-aware timestamps, finite reflectance fractions, and strict input fields.
- NDVI, NDMI, and NDBI calculations, daily trends, region/site summaries, and consecutive-observation NDVI change signals.
- JSON, GeoJSON Point FeatureCollection, and CSV ingestion with size limits, batch validation, and duplicate handling.
- CSV export, versioned API, optional bearer-token write access, and security response headers.
- Atomic JSON persistence with synthetic first-run demonstration observations.
- Automated unit/API tests, GitHub Actions CI, Docker deployment, and operational documentation.

### Notes

- The initial release is a single-node analytics workspace. It does not include provider imagery downloads, atmospheric correction, multi-user identity, a transactional multi-node database, or hosted deployment.
- The first-run dataset is synthetic, not live satellite data.
