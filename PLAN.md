# EON delivery plan

## Product definition

Deliver a self-hosted Earth-observation analytics workspace that accepts prepared, point-level satellite reflectance observations and provides transparent spectral-index calculations, site/regional summaries, time-series analysis, and candidate change signals. The project does not claim to provide satellite-provider connectivity, image processing, atmospheric correction, or verified incident detection.

## Definition of done

- [x] Preserve the starter repository state before modifications (backup branch created at the original tip).
- [x] Record the initial repository inventory, history, issues, pull requests, and test baseline.
- [x] Define a maintainable Python/FastAPI application architecture and isolated test construction.
- [x] Add strict observation validation for coordinates, timestamps, finite reflectance, cloud cover, and unexpected fields.
- [x] Implement deterministic NDVI, NDMI, and NDBI calculations with zero-denominator handling.
- [x] Implement regional/site summaries, time series, and explainable NDVI change-screening rules.
- [x] Implement JSON, GeoJSON Point FeatureCollection, and CSV ingestion with batch validation and duplicate handling.
- [x] Implement bounded imports, optional write-token authentication, response security headers, and safe persistence behavior.
- [x] Deliver a responsive, accessible dashboard with overview, catalogue, intelligence, and ingestion views.
- [x] Add focused unit, repository, and API integration tests.
- [x] Add reproducible local setup, configuration reference, API documentation, Docker deployment, and CI workflow.
- [x] Add changelog and continuity log.
- [ ] Verify installation and test execution on GitHub Actions after push.
- [ ] Build and smoke-test a fresh clone from the README in an environment with GitHub and package-registry network access.
- [ ] Create and push a release tag using an available GitHub tag-object API.

## Prioritized milestones

### M0 — Preserve and understand (complete)

Read the complete eight-path starter tree, README, source, requirements, tests, recent commits, branch metadata, issues, pull requests, and release state. The baseline had two commits, a single unprotected `main` branch, a no-op entry point, no runtime dependencies, and one placeholder test.

### M1 — Core data and analytics (complete)

Implement the typed observation contract, deterministic demonstration records, atomic JSON repository, normalized-difference indices, site summaries, temporal trends, and NDVI change screening.

### M2 — API and ingestion (complete)

Implement a versioned FastAPI API, JSON/GeoJSON/CSV parsing, validation, duplicate rules, pagination/filters, CSV export, optional bearer auth, and HTTP security headers.

### M3 — User experience (complete)

Implement a responsive command-center interface with overview metrics, geographic plot, screening feed, trend visualization, regional footprint, catalogue, filtering, ingestion workflow, accessible controls, and error/loading feedback.

### M4 — Quality, operations, and documentation (complete in repository; external verification pending)

Add unit/integration tests, pinned dependencies, GitHub Actions CI, a non-root hardened Docker image, persistent Compose volume, health check, configuration example, README, API guide, changelog, and progress log. Confirm external CI and clean-clone behavior after the GitHub update.

## Decisions and non-goals

- Keep the starter repository's Python purpose; avoid an unrelated framework or paid hosted service.
- Keep the first deployment single-node and dependency-light. The JSON repository is atomic and thread-safe inside one process; it is not presented as multi-process transactional storage.
- Make synthetic sample data explicit and reproducible. It is only for product exploration.
- Do not add a license because the starter repository had none.
- Do not claim a live deployment or CI success without an observed result.
