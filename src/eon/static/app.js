"use strict";
const $ = (selector) => document.querySelector(selector);
const fmt = (value, digits = 2) => value === null || value === undefined ? "—" : Number(value).toFixed(digits);
const safe = (value) => String(value ?? "").replace(/[&<>"']/g, (char) => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[char]));
async function getJSON(url) {
  const response = await fetch(url, {headers: {"Accept":"application/json"}});
  if (!response.ok) throw new Error("API request failed (" + response.status + ")");
  return response.json();
}
function renderSites(sites) {
  const body = $("#sites-body");
  if (!sites.length) { body.innerHTML = '<tr><td colspan="5" class="empty">No site records are available.</td></tr>'; return; }
  body.innerHTML = sites.map((site) => `<tr><td><div class="site-name">${safe(site.site_name)}</div><div class="site-region">${safe(site.region)}</div></td><td>${site.observation_count}</td><td class="ndvi">${fmt(site.latest_ndvi,3)}</td><td>${fmt(site.latest_cloud_cover_pct,0)}%</td><td>${safe(new Date(site.latest_acquired_at).toLocaleDateString())}</td></tr>`).join("");
}
function renderAlerts(alerts) {
  $("#signal-count").textContent = alerts.length;
  $("#alerts-list").innerHTML = alerts.length ? alerts.slice(0,5).map((alert) => `<div class="alert-row"><span class="alert-mark ${alert.severity === "high" ? "high" : ""}"></span><div><b>${safe(alert.site_name)} · ${safe(alert.severity.toUpperCase())}</b><p>${safe(alert.message)}</p><small>Δ NDVI ${fmt(alert.delta_ndvi,3)} · ${safe(new Date(alert.observed_at).toLocaleDateString())} · ${safe(alert.confidence)} confidence</small></div></div>`).join("") : '<div class="empty">No screening candidates detected in the current time series.</div>';
}
function renderMap(sites, alerts) {
  const root = $("#map-points");
  const changed = new Set(alerts.map((row) => row.site_id));
  root.innerHTML = sites.map((site) => {
    const x = Math.max(8, Math.min(92, (Number(site.longitude) + 180) / 360 * 100));
    const y = Math.max(12, Math.min(88, (90 - Number(site.latitude)) / 180 * 100));
    return `<span class="map-point ${changed.has(site.site_id) ? "alert" : ""}" style="left:${x}%;top:${y}%" title="${safe(site.site_name)}"></span>`;
  }).join("");
}
async function refresh() {
  try {
    const [summary, sites, alerts] = await Promise.all([
      getJSON("/api/v1/analytics/summary"), getJSON("/api/v1/sites"), getJSON("/api/v1/analytics/alerts")
    ]);
    $("#metric-observations").textContent = summary.observation_count.toLocaleString();
    $("#metric-sites").textContent = summary.site_count.toLocaleString();
    $("#metric-ndvi").textContent = fmt(summary.mean_ndvi,3);
    $("#metric-alerts").textContent = alerts.length.toLocaleString();
    renderSites(sites); renderAlerts(alerts); renderMap(sites, alerts);
    $("#updated-at").textContent = "Refreshed " + new Date().toLocaleTimeString();
  } catch (error) {
    $("#updated-at").textContent = "Unable to reach the API";
    $("#sites-body").innerHTML = '<tr><td colspan="5" class="empty">The observation service is unavailable. Refresh after checking the API.</td></tr>';
    $("#alerts-list").innerHTML = '<div class="empty">Change signals could not be loaded.</div>';
  }
}
$("#export-button").addEventListener("click", () => { window.location.assign("/api/v1/export.csv"); });
$("#import-file").addEventListener("change", async (event) => {
  const file = event.target.files && event.target.files[0];
  if (!file) return;
  const status = $("#import-status");
  if (file.size > 5 * 1024 * 1024) { status.textContent = "File exceeds the 5 MB default limit."; event.target.value = ""; return; }
  const token = window.prompt("Enter the EON API bearer token (leave blank only when write authentication is disabled):");
  if (token === null) { event.target.value = ""; return; }
  status.textContent = "Validating and importing " + file.name + "…";
  try {
    const type = file.name.toLowerCase().endsWith(".csv") ? "text/csv" : file.name.toLowerCase().endsWith(".geojson") ? "application/geo+json" : "application/json";
    const headers = {"Content-Type":type};
    if (token.trim()) headers.Authorization = "Bearer " + token.trim();
    const response = await fetch("/api/v1/observations/import", {method:"POST", headers, body:file});
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail ? JSON.stringify(result.detail) : "Import failed");
    status.textContent = result.created + " records added; " + result.skipped_duplicates + " duplicates skipped.";
    await refresh();
  } catch (error) { status.textContent = "Import not completed: " + error.message; }
  finally { event.target.value = ""; }
});
refresh();
