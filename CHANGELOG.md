# Changelog

All notable changes to EON are recorded here.

## [Unreleased]

### Added

- Append-only JSONL audit history for successful observation creation, batch import and deletion.
- SHA-256 hash chaining and an integrity-verification endpoint.
- Authenticated, filterable and paginated audit event API.
- Audit persistence, integrity, tamper-detection, API authorization and fail-closed mutation tests.
- Preflight integrity checks that reject create/import/delete when the existing audit chain is already corrupt.
- Operations guidance for audit review, backup consistency and integrity failures.

### Notes

- Audit events store metadata and aggregate import counts, not bearer tokens or full observation payloads.
- Hash chaining detects changes but does not provide external immutability or a digital signature.
- Audit and observation persistence are separate single-process files, not a cross-file transaction.

## [1.1.0] - 2026-12-24

### Added

- Metadata quality score, tier and flags on enriched records, with aggregate quality endpoint.
- NDVI, NDMI and NDBI daily, weekly and monthly trend aggregation.
- Per-site linear trend direction, 30-day slope and R² descriptive statistic.
- Cloud-gated change screening across selectable spectral indices.
- WGS 84 bounding-box and selected-index/quality catalogue filters.
- Site profile endpoint and GeoJSON FeatureCollection export.
- Formula-neutralized CSV text export.
- Advanced dashboard with coordinate plot, site/region filters, spectral trend chart, quality distribution and bearer-token input.
- Production-mode startup guard requiring a configured write token.
- Additional analytics, API, cloud-gating, geospatial, quality and CSV security tests.

### Changed

- Updated API and operational documentation for the analyst-grade workflows.
- Docker Compose now always runs in production mode.

### Notes

- Metadata quality and change screening are heuristics, not pixel QA or verified environmental events.
- Storage remains a single-process JSON implementation; horizontal scaling still requires a transactional database adapter.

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
