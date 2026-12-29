"use strict";

import {escapeHTML, formatNumber} from "./ui.js";

const MAP_LEFT = 12;
const MAP_TOP = 20;
const MAP_WIDTH = 976;
const MAP_HEIGHT = 370;

export function mapMarkerMarkup(sites, alerts = []) {
  const changed = new Set(alerts.map((alert) => alert.site_id));
  return sites.map((site) => {
    const longitude = Number(site.longitude);
    const latitude = Number(site.latitude);
    if (!Number.isFinite(longitude) || !Number.isFinite(latitude)
      || longitude < -180 || longitude > 180 || latitude < -90 || latitude > 90) return "";
    const x = MAP_LEFT + ((longitude + 180) / 360) * MAP_WIDTH;
    const y = MAP_TOP + ((90 - latitude) / 180) * MAP_HEIGHT;
    const siteId = escapeHTML(site.site_id);
    const siteName = escapeHTML(site.site_name);
    const className = changed.has(site.site_id) ? "map-point alert" : "map-point";
    return `<circle class="${className}" data-site-id="${siteId}" tabindex="0" role="button"
      aria-label="Open ${siteName} site profile" cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="7">
      <title>${siteName} · ${siteId} · ${formatNumber(site.latest_ndvi, 3)} NDVI</title>
    </circle>`;
  }).join("");
}

export function trendChartMarkup(points, selectedIndex = "ndvi") {
  const valid = points.filter((point) => Number.isFinite(Number(point.mean_value)));
  if (!valid.length) {
    return `<div class="chart-empty"><span class="empty-chart-mark">⌁</span>
      <b>No valid ${escapeHTML(selectedIndex.toUpperCase())} values</b>
      <span>Try another site or aggregation interval.</span></div>`;
  }

  const width = 960;
  const height = 270;
  const left = 58;
  const right = 24;
  const top = 25;
  const bottom = 45;
  const plotWidth = width - left - right;
  const plotHeight = height - top - bottom;
  const values = valid.map((point) => Number(point.mean_value));
  const min = Math.max(-1, Math.min(-0.1, Math.min(...values) - 0.12));
  const max = Math.min(1, Math.max(0.1, Math.max(...values) + 0.12));
  const span = Math.max(0.2, max - min);
  const x = (index) => left + (valid.length < 2 ? plotWidth / 2 : index * plotWidth / (valid.length - 1));
  const y = (value) => top + ((max - value) / span) * plotHeight;
  const path = valid.map((point, index) => (
    (index === 0 ? "M" : "L") + x(index).toFixed(1) + "," + y(Number(point.mean_value)).toFixed(1)
  )).join(" ");
  const area = path + ` L ${x(valid.length - 1).toFixed(1)},${(top + plotHeight).toFixed(1)} L ${left},${(top + plotHeight).toFixed(1)} Z`;
  const ticks = Array.from({length:5}, (_, index) => min + ((max - min) * index / 4));
  const grid = ticks.map((value) => (
    `<g><line class="chart-grid-line" x1="${left}" y1="${y(value)}" x2="${width-right}" y2="${y(value)}"></line>
    <text class="chart-axis-label" x="8" y="${y(value)+4}">${value.toFixed(2)}</text></g>`
  )).join("");
  const pointsMarkup = valid.map((point, index) => (
    `<circle class="trend-point" cx="${x(index)}" cy="${y(Number(point.mean_value))}" r="5" tabindex="0">
      <title>${escapeHTML(point.date)} · ${escapeHTML(selectedIndex.toUpperCase())} ${formatNumber(point.mean_value,4)} · ${Number(point.sample_count)||0} samples</title>
    </circle>`
  )).join("");
  const labelIndices = [...new Set([0, Math.floor((valid.length - 1) / 2), valid.length - 1])];
  const labels = labelIndices.map((index) => (
    `<text class="chart-axis-label" text-anchor="middle" x="${x(index)}" y="${height-12}">${escapeHTML(valid[index].date)}</text>`
  )).join("");
  return `<svg class="trend-svg" viewBox="0 0 ${width} ${height}" role="img"
    aria-label="${escapeHTML(selectedIndex.toUpperCase())} time series">
    <defs>
      <linearGradient id="trend-stroke" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#42dec9"/><stop offset="1" stop-color="#a18cff"/></linearGradient>
      <linearGradient id="trend-fill" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#42dec9" stop-opacity=".21"/><stop offset="1" stop-color="#42dec9" stop-opacity="0"/></linearGradient>
    </defs>
    ${grid}<path class="trend-area" d="${area}"></path><path class="trend-line" d="${path}"></path>${pointsMarkup}${labels}
  </svg>`;
}
