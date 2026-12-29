"use strict";

import {
  $, $$, escapeHTML, formatNumber, formatInteger, formatDate, humanize,
  fetchJSON, showToast, animateMetric, applyTheme, initializeTheme,
} from "./ui.js";
import {mapMarkerMarkup, trendChartMarkup} from "./charts.js";

const state = {
  sites: [], regions: [], alerts: [], summary: null, quality: null, metadata: null,
  page: 1, pageSize: 8, filteredSiteCount: 0, siteQuery: "", globalQuery: "", region: "", qualityTier: "",
  sort: "name", alertSeverity: "all", alertIndex: "all", refreshTimer: null,
  busy: false, trend: [], selectedSiteId: "", activeProfile: null,
};

function setText(selector, value) {
  const node = $(selector);
  if (node) node.textContent = value;
}

function setConnection(online, detail = "") {
  const led = $("#connection-led");
  const status = $("#system-status");
  if (led) led.className = "connection-led " + (online ? "online" : "offline");
  setText("#system-status", online ? "SYSTEM ONLINE" : "API UNAVAILABLE");
  setText("#api-state", online ? "EON API ONLINE" : "API CONNECTION LOST");
  setText("#connection-detail", detail || (online ? "Workspace responding" : "Check the API service"));
}

function updateActiveFilters() {
  const filters = [];
  if (state.siteQuery) filters.push("Search: " + state.siteQuery);
  if (state.region) filters.push("Region: " + state.region);
  if (state.qualityTier) filters.push("Quality: " + humanize(state.qualityTier));
  $("#active-filters").innerHTML = filters.map((filter) => (
    `<span class="filter-chip">${escapeHTML(filter)}</span>`
  )).join("");
  setText("#site-result-count", state.filteredSiteCount + " MATCHING SITES");
}

function filteredSites() {
  const query = state.siteQuery.trim().toLocaleLowerCase();
  return state.sites.filter((site) => {
    const matchesQuery = !query || (
      site.site_name + " " + site.site_id + " " + site.region
    ).toLocaleLowerCase().includes(query);
    return matchesQuery
      && (!state.region || site.region === state.region)
      && (!state.qualityTier || site.quality_tier === state.qualityTier);
  }).sort((left, right) => {
    if (state.sort === "observations") return right.observation_count - left.observation_count;
    if (state.sort === "ndvi") return (right.latest_ndvi ?? -2) - (left.latest_ndvi ?? -2);
    if (state.sort === "quality") return (right.metadata_quality_score ?? -1) - (left.metadata_quality_score ?? -1);
    return left.site_name.localeCompare(right.site_name);
  });
}

function renderSites() {
  const sites = filteredSites();
  state.filteredSiteCount = sites.length;
  const pageCount = Math.max(1, Math.ceil(sites.length / state.pageSize));
  state.page = Math.min(state.page, pageCount);
  const start = (state.page - 1) * state.pageSize;
  const visible = sites.slice(start, start + state.pageSize);
  const body = $("#sites-body");
  if (!visible.length) {
    body.innerHTML = '<tr><td colspan="7" class="empty-cell">No sites match these filters. Clear filters to view the full register.</td></tr>';
  } else {
    body.innerHTML = visible.map((site) => {
      const direction = site.ndvi_trend?.direction || "insufficient_data";
      const id = escapeHTML(site.site_id);
      return `<tr>
        <td><button class="site-link" type="button" data-open-site="${id}">${escapeHTML(site.site_name)}</button><div class="site-region">${escapeHTML(site.region)} · ${id}</div></td>
        <td>${formatInteger(site.observation_count)}</td>
        <td class="ndvi-value">${formatNumber(site.latest_ndvi,3)}</td>
        <td><span class="trend-chip ${escapeHTML(direction)}">${escapeHTML(humanize(direction))}</span></td>
        <td><span class="quality-chip ${escapeHTML(site.quality_tier)}">${escapeHTML(humanize(site.quality_tier))}</span></td>
        <td>${escapeHTML(formatDate(site.latest_acquired_at))}</td>
        <td><button class="site-open" type="button" data-open-site="${id}" aria-label="Open ${escapeHTML(site.site_name)} profile">↗</button></td>
      </tr>`;
    }).join("");
  }
  setText("#site-page-label", sites.length ? `Showing ${start + 1}–${Math.min(start + state.pageSize, sites.length)} of ${sites.length} sites` : "No matching sites");
  setText("#site-page-number", state.page + " / " + pageCount);
  $("#site-prev").disabled = state.page <= 1;
  $("#site-next").disabled = state.page >= pageCount;
  updateActiveFilters();
}

function populateControls() {
  const region = $("#region-filter");
  const previous = state.region;
  region.innerHTML = '<option value="">All regions</option>' + state.regions.map((value) => (
    `<option value="${escapeHTML(value)}">${escapeHTML(value)}</option>`
  )).join("");
  region.value = state.regions.includes(previous) ? previous : "";
  state.region = region.value;

  const trendSite = $("#trend-site");
  const priorSite = state.selectedSiteId || trendSite.value;
  trendSite.innerHTML = '<option value="">Select a site</option>' + state.sites.map((site) => (
    `<option value="${escapeHTML(site.site_id)}">${escapeHTML(site.site_name)} · ${escapeHTML(site.site_id)}</option>`
  )).join("");
  if (state.sites.some((site) => site.site_id === priorSite)) {
    trendSite.value = priorSite;
  } else if (state.sites.length) {
    trendSite.value = state.sites[0].site_id;
  }
  state.selectedSiteId = trendSite.value;
}

function renderMap() {
  $("#map-markers").innerHTML = mapMarkerMarkup(state.sites, state.alerts);
  setText("#map-tooltip", state.sites.length
    ? "Select a site marker to inspect its profile."
    : "Import or add observations to populate the spatial view.");
}

function renderQuality() {
  const quality = state.quality || {};
  const tiers = quality.quality_tiers || {};
  const usable = Number(tiers.usable || 0);
  const caution = Number(tiers.caution || 0);
  const review = Number(tiers.review || 0);
  const total = usable + caution + review;
  const circumference = 2 * Math.PI * 72;
  const parts = [
    {selector:"#quality-ring-usable", value:usable, offset:0},
    {selector:"#quality-ring-caution", value:caution, offset:usable},
    {selector:"#quality-ring-review", value:review, offset:usable + caution},
  ];
  parts.forEach((part) => {
    const element = $(part.selector);
    const length = total ? circumference * part.value / total : 0;
    const offset = total ? -circumference * part.offset / total : 0;
    element.style.strokeDasharray = `${length} ${circumference - length}`;
    element.style.strokeDashoffset = String(offset);
  });
  setText("#quality-score", formatNumber(quality.mean_metadata_quality_score,1));
  setText("#quality-total", formatInteger(quality.observation_count || 0));
  setText("#quality-usable", formatInteger(usable));
  setText("#quality-caution", formatInteger(caution));
  setText("#quality-review", formatInteger(review));
  setText("#quality-note", `${quality.high_cloud_observations || 0} high-cloud · ${quality.synthetic_observations || 0} synthetic`);
  setText("#quality-footnote", quality.method_note || "Metadata screen only. This is not a pixel-level quality product.");
}

function filteredAlerts() {
  return state.alerts.filter((alert) => (
    (state.alertSeverity === "all" || alert.severity === state.alertSeverity)
    && (state.alertIndex === "all" || alert.index === state.alertIndex)
  ));
}

function renderAlerts() {
  const alerts = filteredAlerts();
  setText("#signal-count", formatInteger(state.alerts.length));
  setText("#nav-alert-count", state.alerts.length > 99 ? "99+" : String(state.alerts.length));
  const root = $("#alerts-list");
  if (!alerts.length) {
    root.innerHTML = '<div class="empty-cell-block">No change candidates match these filters. The queue will update when qualifying records are available.</div>';
    return;
  }
  root.innerHTML = alerts.slice(0, 12).map((alert) => {
    const high = alert.severity === "high";
    return `<article class="signal-card">
      <span class="signal-mark ${high ? "high" : ""}"></span>
      <div class="signal-card-content">
        <div class="signal-card-top"><b>${escapeHTML(alert.site_name)}</b><span class="signal-priority ${high ? "high" : ""}">${escapeHTML(alert.severity.toUpperCase())}</span></div>
        <p>${escapeHTML(alert.message)}</p>
        <div class="signal-card-meta"><span>${escapeHTML(alert.index)} Δ ${formatNumber(alert.delta,3)}</span><span>${escapeHTML(formatDate(alert.observed_at))}</span><span>CLOUD ${formatNumber(alert.max_cloud_cover_pct,0)}%</span><span>${escapeHTML(alert.confidence.toUpperCase())}</span></div>
        <button class="signal-open" type="button" data-open-site="${escapeHTML(alert.site_id)}">Inspect site profile ↗</button>
      </div>
    </article>`;
  }).join("");
}

function renderTrendSummary(points, index) {
  if (!points.length) {
    setText("#trend-summary", "No temporal profile is available for the selected site and index.");
    return;
  }
  const first = Number(points[0].mean_value);
  const last = Number(points.at(-1).mean_value);
  const delta = last - first;
  setText("#trend-summary", `${points.length} periods · ${index.toUpperCase()} change ${delta >= 0 ? "+" : ""}${formatNumber(delta,4)} from first to latest · latest ${formatNumber(last,4)}`);
}

async function refreshTrend() {
  const siteId = $("#trend-site").value;
  if (!siteId) {
    $("#trend-chart").innerHTML = '<div class="chart-empty"><span class="empty-chart-mark">⌁</span><b>Select an observation site</b><span>A temporal profile will appear here.</span></div>';
    setText("#trend-summary", "Choose a site to inspect its spectral time series.");
    return;
  }
  const index = $("#trend-index").value;
  const interval = $("#trend-interval").value;
  state.selectedSiteId = siteId;
  setText("#trend-summary", "Loading " + index.toUpperCase() + " profile…");
  $("#trend-chart").setAttribute("aria-busy","true");
  try {
    const params = new URLSearchParams({site_id:siteId,index,interval});
    const points = await fetchJSON("/api/v1/analytics/trends?" + params.toString());
    state.trend = points;
    $("#trend-chart").innerHTML = trendChartMarkup(points,index);
    renderTrendSummary(points,index);
  } catch (error) {
    setText("#trend-summary", "Unable to load trend: " + error.message);
    showToast("Trend data could not be loaded.", "error");
  } finally {
    $("#trend-chart").setAttribute("aria-busy","false");
  }
}

function renderWorkspace(data) {
  state.summary = data.summary;
  state.sites = data.sites;
  state.alerts = data.alerts;
  state.quality = data.quality;
  state.regions = data.regions;
  state.metadata = data.metadata;

  animateMetric($("#metric-observations"), data.summary.observation_count, 0);
  animateMetric($("#metric-sites"), data.summary.site_count, 0);
  animateMetric($("#metric-ndvi"), data.summary.mean_ndvi, 3);
  animateMetric($("#metric-alerts"), data.alerts.length, 0);
  setText("#api-version", "v" + data.metadata.version);
  setText("#storage-mode", humanize(data.metadata.storage_mode));
  setText("#updated-at", "Last sync · " + new Date().toLocaleTimeString());
  setConnection(true, data.metadata.api_token_required_for_writes ? "Write authentication enabled" : "Local development write mode");
  populateControls();
  renderMap();
  renderQuality();
  renderSites();
  renderAlerts();
}

async function refresh(options = {}) {
  if (state.busy) return;
  state.busy = true;
  const buttons = [$("#refresh-button"),$("#hero-refresh")];
  buttons.forEach((button) => button?.classList.add("is-loading"));
  try {
    const [summary,sites,alerts,quality,regions,metadata,readiness] = await Promise.all([
      fetchJSON("/api/v1/analytics/summary"),
      fetchJSON("/api/v1/sites"),
      fetchJSON("/api/v1/analytics/alerts"),
      fetchJSON("/api/v1/analytics/quality"),
      fetchJSON("/api/v1/regions"),
      fetchJSON("/api/v1/metadata"),
      fetchJSON("/api/v1/health/ready").catch((error) => ({status:"not_ready",error:error.message})),
    ]);
    renderWorkspace({summary,sites,alerts,quality,regions,metadata});
    if (readiness && readiness.status !== "ready") {
      $("#connection-led").className = "connection-led offline";
      setText("#system-status","STORAGE DEGRADED");
      setText("#api-state","EON API RESPONDING");
      setText("#connection-detail","Storage readiness check failed");
      setText("#storage-mode","NOT READY");
      showToast("EON API responded, but storage readiness failed.", "error");
    }
    await refreshTrend();
    if (!options.quiet) showToast("Workspace intelligence refreshed.", "success", 2200);
  } catch (error) {
    setConnection(false,error.message);
    setText("#updated-at","Unable to refresh workspace");
    showToast("Workspace refresh failed: " + error.message,"error");
  } finally {
    state.busy = false;
    buttons.forEach((button) => button?.classList.remove("is-loading"));
  }
}

function openDialog() {
  const dialog = $("#site-dialog");
  if (typeof dialog.showModal === "function") dialog.showModal();
  else dialog.setAttribute("open","");
}

function closeDialog() {
  const dialog = $("#site-dialog");
  if (typeof dialog.close === "function" && dialog.open) dialog.close();
  else dialog.removeAttribute("open");
}

async function openSiteProfile(siteId) {
  const site = state.sites.find((item) => item.site_id === siteId);
  if (!site) return;
  openDialog();
  setText("#site-dialog-title",site.site_name);
  $("#site-dialog-content").innerHTML = '<div class="dialog-loading">Loading observation history and spectral profile…</div>';
  try {
    const index = $("#trend-index").value;
    const interval = $("#trend-interval").value;
    const params = new URLSearchParams({index,interval});
    const profile = await fetchJSON("/api/v1/analytics/sites/" + encodeURIComponent(siteId) + "?" + params.toString());
    state.activeProfile = profile;
    const item = profile.site;
    const observations = [...(profile.observations || [])].sort((a,b) => new Date(b.acquired_at)-new Date(a.acquired_at)).slice(0,6);
    $("#site-dialog-content").innerHTML = `
      <div class="dialog-stats">
        <div class="dialog-stat"><span>OBSERVATIONS</span><b>${formatInteger(item.observation_count)}</b></div>
        <div class="dialog-stat"><span>LATEST NDVI</span><b>${formatNumber(item.latest_ndvi,3)}</b></div>
        <div class="dialog-stat"><span>QUALITY SCORE</span><b>${formatNumber(item.metadata_quality_score,1)}</b></div>
      </div>
      <h3 class="dialog-section-title">Site details</h3>
      <div class="dialog-observations">
        <div class="dialog-observation"><span>Site identifier</span><b>${escapeHTML(item.site_id)}</b></div>
        <div class="dialog-observation"><span>Region</span><b>${escapeHTML(item.region)}</b></div>
        <div class="dialog-observation"><span>Coordinates</span><b>${formatNumber(item.latitude,4)}, ${formatNumber(item.longitude,4)}</b></div>
        <div class="dialog-observation"><span>Latest acquisition</span><b>${escapeHTML(formatDate(item.latest_acquired_at))}</b></div>
        <div class="dialog-observation"><span>Latest sensor</span><b>${escapeHTML(observations[0]?.sensor || "Unspecified")}</b></div>
      </div>
      <h3 class="dialog-section-title">Recent observations</h3>
      <div class="dialog-observations">
        ${observations.length ? observations.map((observation) => `
          <div class="dialog-observation"><span>${escapeHTML(formatDate(observation.acquired_at))} · cloud ${formatNumber(observation.cloud_cover_pct,0)}%</span><b>NDVI ${formatNumber(observation.ndvi,3)} · NDMI ${formatNumber(observation.ndmi,3)}</b></div>
        `).join("") : '<div class="dialog-observation">No observations recorded.</div>'}
      </div>`;
  } catch (error) {
    $("#site-dialog-content").innerHTML = '<div class="dialog-loading">Site profile could not be loaded: ' + escapeHTML(error.message) + '</div>';
  }
}

async function uploadFile(file) {
  if (!file) return;
  const status = $("#import-status");
  const stateLabel = $("#import-state");
  const accepted = /\.(json|geojson|csv)$/i.test(file.name);
  if (!accepted) {
    status.textContent = "Unsupported file. Choose JSON, GeoJSON or CSV.";
    stateLabel.textContent = "INVALID FILE";
    stateLabel.className = "import-state error";
    showToast("Choose a JSON, GeoJSON or CSV file.", "error");
    return;
  }
  if (file.size > 50 * 1024 * 1024) {
    status.textContent = "File exceeds the 50 MB platform ceiling.";
    stateLabel.textContent = "TOO LARGE";
    stateLabel.className = "import-state error";
    showToast("File exceeds the maximum 50 MB platform ceiling.", "error");
    return;
  }
  stateLabel.textContent = "IMPORTING";
  stateLabel.className = "import-state working";
  status.textContent = "Validating and importing " + file.name + "…";
  const headers = {"Content-Type":file.name.toLowerCase().endsWith(".csv") ? "text/csv"
    : file.name.toLowerCase().endsWith(".geojson") ? "application/geo+json" : "application/json"};
  const token = $("#api-token").value.trim();
  if (token) headers.Authorization = "Bearer " + token;
  try {
    const response = await fetch("/api/v1/observations/import",{method:"POST",headers,body:file});
    let result;
    try { result = await response.json(); } catch { result = {}; }
    if (!response.ok) {
      const detail = typeof result.detail === "string" ? result.detail : JSON.stringify(result.detail || {});
      throw new Error(detail || "Import failed (" + response.status + ")");
    }
    const message = result.created + " records added · " + result.skipped_duplicates + " duplicates skipped.";
    status.textContent = message;
    stateLabel.textContent = "COMPLETE";
    stateLabel.className = "import-state";
    showToast(message,"success");
    await refresh({quiet:true});
  } catch (error) {
    status.textContent = "Import not completed: " + error.message;
    stateLabel.textContent = "FAILED";
    stateLabel.className = "import-state error";
    showToast("Import failed: " + error.message,"error");
  } finally {
    $("#import-file").value = "";
    $("#drop-zone").classList.remove("dragover");
  }
}

function setAutoRefresh(enabled) {
  const button = $("#auto-refresh");
  if (state.refreshTimer) window.clearInterval(state.refreshTimer);
  state.refreshTimer = null;
  button.setAttribute("aria-pressed",String(enabled));
  button.classList.toggle("active",enabled);
  button.title = enabled ? "Disable automatic refresh" : "Enable automatic refresh";
  if (enabled) {
    state.refreshTimer = window.setInterval(() => refresh({quiet:true}),60_000);
    showToast("Automatic refresh enabled · every 60 seconds.","success");
  } else {
    showToast("Automatic refresh disabled.");
  }
}

function updateNavigation() {
  const sections = $$("main section[id]");
  if (!("IntersectionObserver" in window)) return;
  const observer = new IntersectionObserver((entries) => {
    const visible = entries.filter((entry) => entry.isIntersecting)
      .sort((a,b) => b.intersectionRatio-a.intersectionRatio)[0];
    if (!visible) return;
    $$(".nav-link[data-nav]").forEach((link) => link.classList.toggle("active",link.dataset.nav === visible.target.id));
    setText("#breadcrumb-current",humanize(visible.target.id).toUpperCase());
  },{rootMargin:"-18% 0px -68% 0px",threshold:[0,.1,.4,.7]});
  sections.forEach((section) => observer.observe(section));
}

function bindEvents() {
  $("#theme-toggle").addEventListener("click",() => {
    applyTheme(document.documentElement.dataset.theme === "dark" ? "light" : "dark");
  });
  $("#refresh-button").addEventListener("click",() => refresh());
  $("#hero-refresh").addEventListener("click",() => refresh());
  $("#auto-refresh").addEventListener("click",() => setAutoRefresh($("#auto-refresh").getAttribute("aria-pressed") !== "true"));
  $("#top-import-button").addEventListener("click",() => $("#data-studio").scrollIntoView({behavior:"smooth"}));
  $("#mobile-menu").addEventListener("click",() => $("#sidebar").classList.toggle("open"));
  $("#map-reset").addEventListener("click",() => {
    renderMap();
    setText("#map-tooltip","Map view reset. Select a site marker to inspect its profile.");
  });

  const applySearch = (value) => {
    state.siteQuery = value.trim();
    state.globalQuery = value.trim();
    $("#site-search").value = value;
    $("#global-search").value = value;
    state.page = 1;
    renderSites();
  };
  $("#site-search").addEventListener("input",(event) => applySearch(event.target.value));
  $("#global-search").addEventListener("input",(event) => applySearch(event.target.value));
  $("#region-filter").addEventListener("change",(event) => {state.region=event.target.value;state.page=1;renderSites();});
  $("#quality-filter").addEventListener("change",(event) => {state.qualityTier=event.target.value;state.page=1;renderSites();});
  $("#site-sort").addEventListener("change",(event) => {state.sort=event.target.value;state.page=1;renderSites();});
  $("#clear-filters").addEventListener("click",() => {
    state.siteQuery="";state.region="";state.qualityTier="";state.page=1;
    $("#site-search").value="";$("#global-search").value="";$("#region-filter").value="";
    $("#quality-filter").value="";renderSites();
  });
  $("#site-prev").addEventListener("click",() => {state.page=Math.max(1,state.page-1);renderSites();});
  $("#site-next").addEventListener("click",() => {state.page+=1;renderSites();});
  $("#trend-site").addEventListener("change",refreshTrend);
  $("#trend-index").addEventListener("change",refreshTrend);
  $("#trend-interval").addEventListener("change",refreshTrend);
  $("#alert-severity").addEventListener("change",(event) => {state.alertSeverity=event.target.value;renderAlerts();});
  $("#alert-index").addEventListener("change",(event) => {state.alertIndex=event.target.value;renderAlerts();});

  $("#sites-body").addEventListener("click",(event) => {
    const trigger = event.target.closest("[data-open-site]");
    if (trigger) openSiteProfile(trigger.dataset.openSite);
  });
  $("#alerts-list").addEventListener("click",(event) => {
    const trigger = event.target.closest("[data-open-site]");
    if (trigger) openSiteProfile(trigger.dataset.openSite);
  });
  $("#map-markers").addEventListener("click",(event) => {
    const marker = event.target.closest("[data-site-id]");
    if (!marker) return;
    const site = state.sites.find((item) => item.site_id === marker.dataset.siteId);
    if (site) setText("#map-tooltip",site.site_name + " · " + site.region + " · NDVI " + formatNumber(site.latest_ndvi,3));
    openSiteProfile(marker.dataset.siteId);
  });
  $("#map-markers").addEventListener("keydown",(event) => {
    if (event.key !== "Enter" && event.key !== " ") return;
    const marker = event.target.closest("[data-site-id]");
    if (!marker) return;
    event.preventDefault();
    openSiteProfile(marker.dataset.siteId);
  });

  $("#close-site-dialog").addEventListener("click",closeDialog);
  $("#site-dialog").addEventListener("click",(event) => {
    if (event.target === $("#site-dialog")) closeDialog();
  });

  $("#import-file").addEventListener("change",(event) => uploadFile(event.target.files?.[0]));
  const drop = $("#drop-zone");
  ["dragenter","dragover"].forEach((eventName) => drop.addEventListener(eventName,(event) => {
    event.preventDefault();drop.classList.add("dragover");
  }));
  ["dragleave","drop"].forEach((eventName) => drop.addEventListener(eventName,(event) => {
    event.preventDefault();
    if (eventName === "drop") uploadFile(event.dataTransfer.files?.[0]);
    else if (!drop.contains(event.relatedTarget)) drop.classList.remove("dragover");
  }));

  document.addEventListener("keydown",(event) => {
    const target = event.target;
    const editing = target instanceof HTMLElement && (
      target.isContentEditable || ["INPUT","TEXTAREA","SELECT"].includes(target.tagName)
    );
    if (event.key === "/" && !editing) {
      event.preventDefault();$("#global-search").focus();
    } else if ((event.key.toLowerCase() === "r") && !editing && !event.metaKey && !event.ctrlKey) {
      event.preventDefault();refresh();
    } else if (event.key === "Escape") {
      $("#sidebar").classList.remove("open");
    }
  });
  document.querySelectorAll(".nav-link[href^='#']").forEach((link) => link.addEventListener("click",() => {
    $("#sidebar").classList.remove("open");
  }));
}

initializeTheme();
bindEvents();
updateNavigation();
refresh({quiet:true});
