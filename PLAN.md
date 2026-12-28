# EON delivery plan

## Product definition

Deliver a self-hosted Earth-observation analytics workspace that accepts prepared, point-level satellite reflectance observations and provides transparent spectral-index calculations, quality-aware site/regional summaries, time-series analysis, and candidate change signals. EON does not claim satellite-provider connectivity, source-raster processing, atmospheric correction, or verified incident detection.

## Definition of done

- [x] Preserve the starter repository state before modifications (backup branch created at the original tip).
- [x] Record the initial repository inventory, history, issues, pull requests, and test baseline.
- [x] Define a maintainable Python/FastAPI application architecture and isolated test construction.
- [x] Add strict observation validation for coordinates, timestamps, finite reflectance, cloud cover and unexpected fields.
- [x] Implement deterministic NDVI, NDMI and NDBI calculations with zero-denominator handling.
- [x] Implement daily, weekly and monthly index trends plus per-site descriptive slope and R².
- [x] Implement metadata-quality screening, quality flags and quality distribution.
- [x] Implement site/regional summaries and cloud-gated, multi-index change screening.
- [x] Implement JSON, GeoJSON Point FeatureCollection and CSV ingestion with batch validation and duplicate handling.
- [x] Implement bounded imports, production-required write-token authentication, response security headers and safe persistence.
- [x] Add WGS 84 bounding-box, index-range and quality-score catalogue filters.
- [x] Add CSV and GeoJSON export, including spreadsheet-formula neutralization in CSV text.
- [x] Deliver a responsive, accessible dashboard with coordinate plot, filters, trend chart, quality distribution and ingestion/export controls.
- [x] Add focused unit, repository and API integration tests.
- [x] Add reproducible local setup, configuration reference, API documentation, Docker deployment and CI workflow.
- [x] Add changelog and continuity log.
- [x] Add an append-only, hash-chained audit log for successful create/import/delete operations, with paginated events, verification and tamper-detection tests.
- [x] Verify the latest GitHub Actions run for the audit branch: Ruff, compilation, pytest and Docker build all passed on 2026-12-28 (run `52221253728`).
- [ ] Build and smoke-test a clean clone following only the README.
- [ ] Create and push a release tag using an available GitHub tag-object API after CI verification.

## Prioritized milestones

### M0 — Preserve and understand (complete)

Read the original eight-path starter tree, README, source, requirements, tests, recent commits, branch metadata, issues, pull requests and release state. The baseline had two commits, one unprotected `main` branch, a no-op entry point, no runtime dependencies and one placeholder test.

### M1 — Core data and analytics (complete)

Implement the typed observation contract, deterministic synthetic records, atomic JSON repository, normalized-difference indices, metadata-quality screen, site summaries, multi-interval temporal trends and cloud-gated change screening.

### M2 — API and ingestion (complete)

Implement a versioned FastAPI API, JSON/GeoJSON/CSV parsing, validation, duplicate rules, date/region/sensor/spatial/index/quality filters, pagination, CSV/GeoJSON export, optional development auth and mandatory production write auth.

### M3 — Analyst experience (complete)

Implement a responsive command-centre dashboard with coordinate distribution, overview metrics, site/region search, quality profile, interactive site/index/interval time series, screening feed, and ingestion/export controls.

### M4 — Quality, operations and documentation (repository complete; external verification pending)

Add focused tests, Ruff, compilation and Docker checks in GitHub Actions, non-root hardened image, production Compose mode, persistent volume, health check, environment template, README, API guide, data dictionary, changelog and progress log. Resolve any CI failure and perform a clean-clone verification.

### M5 — Auditability and accountable data changes (implemented and CI-validated)

Add a standalone JSONL audit adapter alongside the observation repository. Record successful create, import and delete operations without storing request bodies or credentials. Expose authenticated event listing and chain verification; fail closed when a preflight check detects existing audit corruption; test persistence, tampering, API authorization and blocked mutations; and document backup/recovery boundaries. The audit writer and JSON store remain single-process adapters and do not share an atomic transaction across both files. GitHub Actions run `52221253728` passed Ruff, compilation, all 36 tests and Docker image build on 2026-12-28.

## Decisions and non-goals

- Keep the Python/FastAPI purpose and avoid paid hosted services or unrelated frameworks.
- Keep first deployment single-node. JSON persistence is atomic and thread-safe within one process; it is not presented as multi-process transactional storage.
- Keep synthetic data explicit and reproducible.
- Quality scores and change signals are analyst triage heuristics, not pixel-level QA, causal attribution or verified environmental incidents.
- Do not add a license because the starter repository had none.
- Do not claim a live deployment, CI success or release until the result is observed.


## Next development priorities

See [docs/ROADMAP_NEXT.md](docs/ROADMAP_NEXT.md) for the next engineering sequence: transactional Postgres/PostGIS persistence, dataset provenance, geospatial raster/STAC workflows, asynchronous processing, stronger identity and key management, observability, backup recovery, and scale testing. These are planned extensions, not currently delivered capabilities.
