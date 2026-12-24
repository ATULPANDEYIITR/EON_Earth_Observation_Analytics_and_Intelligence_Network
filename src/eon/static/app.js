"use strict";

const $ = (selector) => document.querySelector(selector);
const state = {sites: [], regions: [], alerts: []};

const safe = (value) => String(value ?? "").replace(/[&<>"']/g, (char) => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
}[char]));
const fmt = (value, digits = 2) => (
  value === null || value === undefined || !Number.isFinite(Number(value))
    ? "—" : Number(value).toFixed(digits)
);
const dateLabel = (value) => {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "—" : date.toLocaleDateString();
};

async function getJSON(url) {
  const response = await fetch(url, {headers: {"Accept": "application/json"}});
  if (!response.ok) throw new Error("API request failed (" + response.status + ")");
  return response.json();
}

function renderSites() {
  const search = $("#site-search").value.trim().toLocaleLowerCase();
  const region = $("#region-filter").value;
  const sites = state.sites.filter((site) => (
    (!region || site.region === region)
    && (!search || (site.site_name + " " + site.site_id + " " + site.region)
      .toLocaleLowerCase().includes(search))
  ));
  const body = $("#sites-body");
  if (!sites.length) {
    body.innerHTML = '<tr><td colspan="6" class="empty">No sites match the current filters.</td></tr>';
    return;
  }
  body.innerHTML = sites.map((site) => {
    const trend = site.ndvi_trend || {};
    const direction = trend.direction || "insufficient_data";
    return `<tr>
      <td><div class="site-name">${safe(site.site_name)}</div><div class="site-region">${safe(site.region)} · ${safe(site.site_id)}</div></td>
      <td>${site.observation_count}</td>
      <td class="ndvi">${fmt(site.latest_ndvi, 3)}</td>
      <td><span class="trend-chip ${safe(direction)}">${safe(direction.replaceAll("_", " "))}</span></td>
      <td><span class="quality-chip ${safe(site.quality_tier)}">${safe(site.quality_tier)}</span></td>
      <td>${safe(dateLabel(site.latest_acquired_at))}</td>
    </tr>`;
  }).join("");
}

function renderMap(sites, alerts) {
  const root = $("#map-markers");
  const changed = new Set(alerts.map((item) => item.site_id));
  root.innerHTML = sites.map((site) => {
    const x = 12 + ((Number(site.longitude) + 180) / 360) * 976;
    const y = 20 + ((90 - Number(site.latitude)) / 180) * 370;
    const className = changed.has(site.site_id) ? "map-point alert" : "map-point";
    return `<circle class="${className}" cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="7">
      <title>${safe(site.site_name)} · ${safe(site.site_id)}</title>
    </circle>`;
  }).join("");
}

function renderQuality(quality) {
  const tiers = quality.quality_tiers || {};
  const usable = Number(tiers.usable || 0);
  const caution = Number(tiers.caution || 0);
  const review = Number(tiers.review || 0);
  const total = Math.max(1, usable + caution + review);
  const usableWidth = 1000 * usable / total;
  const cautionWidth = 1000 * caution / total;
  const reviewWidth = 1000 - usableWidth - cautionWidth;
  $("#quality-score").textContent = fmt(quality.mean_metadata_quality_score, 1);
  $("#quality-usable").textContent = usable;
  $("#quality-caution").textContent = caution;
  $("#quality-review").textContent = review;
  $("#quality-note").textContent = (quality.high_cloud_observations || 0)
    + " high-cloud records · " + (quality.synthetic_observations || 0) + " synthetic";
  $("#quality-footnote").textContent = quality.method_note || "Metadata screen only.";
  $("#quality-usable-bar").setAttribute("width", usableWidth.toFixed(1));
  $("#quality-caution-bar").setAttribute("x", usableWidth.toFixed(1));
  $("#quality-caution-bar").setAttribute("width", cautionWidth.toFixed(1));
  $("#quality-review-bar").setAttribute("x", (usableWidth + cautionWidth).toFixed(1));
  $("#quality-review-bar").setAttribute("width", reviewWidth.toFixed(1));
}

function renderAlerts(alerts) {
  $("#signal-count").textContent = alerts.length;
  $("#alerts-list").innerHTML = alerts.length
    ? alerts.slice(0, 6).map((alert) => `<div class="alert-row">
        <span class="alert-mark ${alert.severity === "high" ? "high" : ""}"></span>
        <div>
          <b>${safe(alert.site_name)} · ${safe(alert.severity.toUpperCase())}</b>
          <p>${safe(alert.message)}</p>
          <small>${safe(alert.index)} Δ ${fmt(alert.delta, 3)} · ${safe(dateLabel(alert.observed_at))}
            · cloud ${fmt(alert.max_cloud_cover_pct, 0)}% · ${safe(alert.confidence)}</small>
        </div>
      </div>`).join("")
    : '<div class="empty">No qualifying change candidates in the current cloud-screened time series.</div>';
}

function renderTrendChart(points, selectedIndex) {
  const root = $("#trend-chart");
  if (!points.length) {
    root.innerHTML = '<div class="empty">No valid values are available for this site and index.</div>';
    $("#trend-summary").textContent = "No temporal profile is available.";
    return;
  }
  const width = 900;
  const height = 250;
  const left = 48;
  const right = 20;
  const top = 18;
  const bottom = 38;
  const values = points.map((point) => Number(point.mean_value));
  const x = (index) => left + (points.length < 2 ? (width - left - right) / 2
    : index * (width - left - right) / (points.length - 1));
  const y = (value) => top + ((1 - Math.max(-1, Math.min(1, value))) / 2)
    * (height - top - bottom);
  const path = points.map((point, index) => (
    (index === 0 ? "M" : "L") + x(index).toFixed(1) + "," + y(Number(point.mean_value)).toFixed(1)
  )).join(" ");
  const grid = [-1, -.5, 0, .5, 1].map((value) => (
    `<line class="chart-grid-line" x1="${left}" y1="${y(value)}" x2="${width - right}" y2="${y(value)}"></line>
    <text class="chart-axis-label" x="8" y="${y(value) + 4}">${value.toFixed(1)}</text>`
  )).join("");
  const circles = points.map((point, index) => (
    `<circle class="trend-point" cx="${x(index)}" cy="${y(Number(point.mean_value))}" r="5">
      <title>${safe(point.date)} · ${safe(selectedIndex.toUpperCase())} ${fmt(point.mean_value, 4)}</title>
    </circle>`
  )).join("");
  const labels = [...new Set([0, Math.floor((points.length - 1) / 2), points.length - 1])].map((index) => (
    `<text class="chart-axis-label" text-anchor="middle" x="${x(index)}" y="${height - 10}">${safe(points[index].date)}</text>`
  )).join("");
  root.innerHTML = `<svg class="trend-svg" viewBox="0 0 ${width} ${height}" role="img"
      aria-label="${safe(selectedIndex.toUpperCase())} time series for selected observation site">
      ${grid}<path class="trend-line" d="${path}"></path>${circles}${labels}
    </svg>`;
  const first = values[0];
  const last = values[values.length - 1];
  const delta = last - first;
  $("#trend-summary").textContent = points.length + " periods · "
    + selectedIndex.toUpperCase() + " change " + (delta >= 0 ? "+" : "") + fmt(delta, 4)
    + " from first to latest period · latest " + fmt(last, 4);
}

async function refreshTrend() {
  const siteId = $("#trend-site").value;
  if (!siteId) return;
  const index = $("#trend-index").value;
  const interval = $("#trend-interval").value;
  $("#trend-summary").textContent = "Loading " + index.toUpperCase() + " profile…";
  try {
    const params = new URLSearchParams({site_id: siteId, index, interval});
    const points = await getJSON("/api/v1/analytics/trends?" + params.toString());
    renderTrendChart(points, index);
  } catch (error) {
    $("#trend-summary").textContent = "Trend data could not be loaded: " + error.message;
    $("#trend-chart").innerHTML = '<div class="empty">Unable to render the selected trend.</div>';
  }
}

function populateControls(sites, regions) {
  const trendSite = $("#trend-site");
  const previousSite = trendSite.value;
  trendSite.innerHTML = '<option value="">Select a site</option>' + sites.map((site) => (
    `<option value="${safe(site.site_id)}">${safe(site.site_name)} · ${safe(site.site_id)}</option>`
  )).join("");
  if (sites.some((site) => site.site_id === previousSite)) trendSite.value = previousSite;
  else if (sites.length) trendSite.value = sites[0].site_id;

  const regionFilter = $("#region-filter");
  const previousRegion = regionFilter.value;
  regionFilter.innerHTML = '<option value="">All regions</option>' + regions.map((region) => (
    `<option value="${safe(region)}">${safe(region)}</option>`
  )).join("");
  if (regions.includes(previousRegion)) regionFilter.value = previousRegion;
}

async function refresh() {
  try {
    const [summary, sites, alerts, quality, regions, metadata] = await Promise.all([
      getJSON("/api/v1/analytics/summary"),
      getJSON("/api/v1/sites"),
      getJSON("/api/v1/analytics/alerts"),
      getJSON("/api/v1/analytics/quality"),
      getJSON("/api/v1/regions"),
      getJSON("/api/v1/metadata"),
    ]);
    state.sites = sites;
    state.regions = regions;
    state.alerts = alerts;
    $("#metric-observations").textContent = summary.observation_count.toLocaleString();
    $("#metric-sites").textContent = summary.site_count.toLocaleString();
    $("#metric-ndvi").textContent = fmt(summary.mean_ndvi, 3);
    $("#metric-alerts").textContent = alerts.length.toLocaleString();
    populateControls(sites, regions);
    renderSites();
    renderMap(sites, alerts);
    renderQuality(quality);
    renderAlerts(alerts);
    $("#system-status").textContent = "SYSTEM ONLINE";
    $("#api-state").textContent = metadata.api_token_required_for_writes
      ? "API online · write token enabled" : "API online · local write mode";
    $("#updated-at").textContent = "Refreshed " + new Date().toLocaleTimeString();
    await refreshTrend();
  } catch (error) {
    $("#system-status").textContent = "API UNAVAILABLE";
    $("#api-state").textContent = "API connection unavailable";
    $("#updated-at").textContent = "Unable to reach the API";
    $("#sites-body").innerHTML = '<tr><td colspan="6" class="empty">The observation service is unavailable. Refresh after checking the API.</td></tr>';
    $("#alerts-list").innerHTML = '<div class="empty">Change signals could not be loaded.</div>';
    $("#quality-footnote").textContent = error.message;
  }
}

$("#site-search").addEventListener("input", renderSites);
$("#region-filter").addEventListener("change", renderSites);
$("#trend-site").addEventListener("change", refreshTrend);
$("#trend-index").addEventListener("change", refreshTrend);
$("#trend-interval").addEventListener("change", refreshTrend);

$("#import-file").addEventListener("change", async (event) => {
  const file = event.target.files && event.target.files[0];
  if (!file) return;
  const status = $("#import-status");
  if (file.size > 50 * 1024 * 1024) {
    status.textContent = "File exceeds the maximum 50 MB platform ceiling.";
    event.target.value = "";
    return;
  }
  status.textContent = "Validating and importing " + file.name + "…";
  try {
    const lowerName = file.name.toLowerCase();
    const type = lowerName.endsWith(".csv") ? "text/csv"
      : lowerName.endsWith(".geojson") ? "application/geo+json" : "application/json";
    const headers = {"Content-Type": type};
    const token = $("#api-token").value.trim();
    if (token) headers.Authorization = "Bearer " + token;
    const response = await fetch("/api/v1/observations/import", {method: "POST", headers, body: file});
    const result = await response.json();
    if (!response.ok) {
      const detail = typeof result.detail === "string" ? result.detail : JSON.stringify(result.detail);
      throw new Error(detail || "Import failed");
    }
    status.textContent = result.created + " records added; "
      + result.skipped_duplicates + " duplicates skipped.";
    await refresh();
  } catch (error) {
    status.textContent = "Import not completed: " + error.message;
  } finally {
    event.target.value = "";
  }
});

refresh();
