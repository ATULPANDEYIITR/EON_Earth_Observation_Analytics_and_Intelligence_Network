# EON next-stage engineering roadmap

This roadmap is based on the current repository architecture. It separates existing capabilities from proposed future work. No external imagery provider, production database, or hosted deployment is claimed by this plan.

## Priority 1 — Persistence and data governance

1. Define repository protocols for observation, audit and dataset persistence.
2. Implement PostgreSQL storage with transactional create/import/delete operations.
3. Add Alembic schema migrations and migration rollback tests.
4. Add PostGIS geometry columns and spatial indexes for site/observation queries.
5. Add database connection pooling, transaction boundaries and health checks.
6. Add dataset records with stable identifiers, ingestion timestamps, processing versions and source manifests.
7. Add provenance lineage linking imported batches, source products and derived analytics.
8. Add deduplication keys based on source product, acquisition time, site and processing version.
9. Add retention, archival, export and deletion policies with audit records.
10. Add recoverable backups, restore drills and documented recovery objectives.

## Priority 2 — Earth-observation interoperability

11. Add STAC Item/Collection metadata import and validation.
12. Add a configurable STAC API catalogue client with time, collection and spatial search.
13. Add GeoTIFF metadata inspection and raster validity checks.
14. Add tiled raster ingestion and windowed processing for bounded memory use.
15. Add explicit CRS validation and coordinate transformation through a maintained geospatial library.
16. Add sensor/band metadata mapping so indices cannot silently combine incompatible bands.
17. Add cloud-mask and quality-band ingestion with source-specific QA provenance.
18. Add raster-derived zonal statistics for selected sites and regions.
19. Add reproducible processing manifests containing software and algorithm versions.
20. Add side-by-side source-product and derived-observation lineage views.

## Priority 3 — Workflow, API and security

21. Add asynchronous import jobs with progress, cancellation and retry semantics.
22. Add an outbox/event mechanism so mutation history and asynchronous jobs remain transactionally consistent.
23. Replace the shared token with user identities, scoped API keys and role-based access control.
24. Add API key rotation, expiry, revocation and last-used metadata.
25. Add configurable request rate limits and abuse controls.
26. Add idempotency keys for write requests and safe replay detection.
27. Add dataset-level validation reports with row-level error exports.
28. Add OpenAPI contract tests, pagination contract tests and API compatibility checks.
29. Add structured JSON logs, request correlation IDs and operational metrics.
30. Add alerting hooks for import failures, storage pressure, audit-integrity failures and service health.

## Priority 4 — Analyst experience and scale

31. Add saved query definitions and reproducible analysis runs.
32. Add configurable region-of-interest polygons and indexed spatial intersections.
33. Add configurable screening rules with version history and explainable outcomes.
34. Add raster preview tiles and map-based comparison when raster support is introduced.
35. Add caching for expensive aggregate analytics with explicit invalidation rules.
36. Add performance tests for large imports, spatial filters, concurrent reads and trend queries.
37. Add load tests against PostgreSQL/PostGIS and multi-worker deployments.
38. Add accessibility checks and browser-level end-to-end tests.
39. Add deployment promotion, rollback, secret management and release automation.
40. Add signed audit checkpoints and immutable external audit archival.

## Recommended sequence

The next practical sequence is repository interfaces, PostgreSQL/PostGIS, dataset provenance, STAC metadata interoperability, GeoTIFF validation and asynchronous ingestion. Multi-user identity and roles should be introduced before exposing a shared hosted service. Raster analytics should only be added with explicit CRS, band mapping, cloud-mask and processing provenance.

## Acceptance criteria

A roadmap item is complete only when it has an integrated implementation, documented configuration and operational behavior, relevant automated tests, security review where applicable, and a separate commit. Provider integrations must use documented APIs and real credentials supplied through configuration; no mocked service should be represented as a live integration.
