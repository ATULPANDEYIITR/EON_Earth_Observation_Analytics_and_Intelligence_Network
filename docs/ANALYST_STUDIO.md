# EON Analyst Studio guide

## Interface overview

The Analyst Studio is a responsive single-page workspace served by FastAPI's existing static asset mount. It uses native JavaScript modules; there is no frontend framework, package dependency or bundler.

The workspace is organized into:

- **Overview:** observation, site, mean NDVI and change-signal counters.
- **Spatial intelligence:** an equirectangular coordinate plot of registered site points. It is not a basemap or satellite imagery layer. Select a marker to open the site profile.
- **Quality profile:** distribution of the existing metadata-quality heuristic into usable, caution and review tiers. It is not pixel-level quality assurance.
- **Observation sites:** searchable and sortable register with region and quality filters, pagination and a site detail dialog.
- **Spectral analytics:** per-site NDVI, NDMI or NDBI time series aggregated daily, weekly or monthly.
- **Change signals:** filter the existing screening candidates by spectral index and severity, then inspect the related site.
- **Data studio:** drag-and-drop or browse for JSON, GeoJSON Point FeatureCollections and CSV imports; export the current catalogue as CSV or GeoJSON.

The site profile dialog uses `GET /api/v1/analytics/sites/{site_id}`. The chart uses `GET /api/v1/analytics/trends`. Other workspace views use the existing summary, sites, quality, regions and alerts endpoints.

## Interaction controls

- The theme control switches between dark and light themes. The selection is stored in the current browser's local storage when available.
- The refresh control reloads workspace data.
- The clock control enables or disables a quiet refresh every 60 seconds.
- Search and filters operate on the site summaries already returned by the API.
- The import drop zone accepts drag-and-drop and file-picker input. It displays the API's created and duplicate counts.
- CSV and GeoJSON exports download the current server-side observation catalogue.

## Keyboard shortcuts

| Key | Action |
|---|---|
| `/` | Focus the global site search when not typing in another field |
| `R` | Refresh workspace data when not typing in another field |
| `Escape` | Close the mobile navigation drawer; native dialog Escape handling is retained |

## Accessibility and motion

The page includes a skip link, labelled controls, semantic sections, an accessible table, keyboard-operable map markers, a labelled site dialog, live status messages and reduced-motion support. Status and error messages are not communicated by colour alone.

## Frontend tests

Run `npm run test:ui` from the repository root. The test suite uses Node's built-in test runner and covers HTML escaping, format helpers, map marker validation, chart rendering and untrusted label handling. CI also runs `node --check` against all frontend modules.

No npm packages are installed and no external JavaScript runtime is loaded by the application.
