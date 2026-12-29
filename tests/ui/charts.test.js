import test from "node:test";
import assert from "node:assert/strict";
import {mapMarkerMarkup, trendChartMarkup} from "../../src/eon/static/charts.js";

test("map marker markup renders coordinate points with a change-signal class", () => {
  const sites = [
    {site_id:"SITE-1",site_name:"Wetland",longitude:88.3,latitude:22.5,latest_ndvi:.61},
    {site_id:"SITE-2",site_name:"Forest",longitude:-70,latitude:-10,latest_ndvi:.72},
  ];
  const markup = mapMarkerMarkup(sites,[{site_id:"SITE-2"}]);

  assert.match(markup,/data-site-id="SITE-1"/);
  assert.match(markup,/map-point alert/);
  assert.match(markup,/Forest/);
});

test("map marker markup excludes invalid coordinates and escapes site labels", () => {
  const sites = [
    {site_id:'<svg onload="x">',site_name:"<script>alert(1)</script>",longitude:0,latitude:0},
    {site_id:"BAD",site_name:"Bad coordinates",longitude:999,latitude:0},
  ];
  const markup = mapMarkerMarkup(sites);

  assert.match(markup,/&lt;svg onload=&quot;x&quot;&gt;/);
  assert.doesNotMatch(markup,/<script>/);
  assert.doesNotMatch(markup,/data-site-id="BAD"/);
});

test("trend markup renders a line, filled area and accessible point labels", () => {
  const markup = trendChartMarkup([
    {date:"2026-01-01",mean_value:.24,sample_count:2},
    {date:"2026-02-01",mean_value:.37,sample_count:3},
    {date:"2026-03-01",mean_value:.31,sample_count:1},
  ],"ndvi");

  assert.match(markup,/<svg/);
  assert.match(markup,/class="trend-area"/);
  assert.match(markup,/class="trend-line"/);
  assert.match(markup,/NDVI/);
  assert.equal((markup.match(/class="trend-point"/g) || []).length,3);
});

test("trend markup returns a helpful empty state when no points are available", () => {
  const markup = trendChartMarkup([],"ndmi");
  assert.match(markup,/No valid NDMI values/);
});

test("trend chart escapes untrusted dates and index names", () => {
  const markup = trendChartMarkup([
    {date:'<script>alert("date")</script>',mean_value:.2,sample_count:1},
  ],'<img src=x onerror="run()">');

  assert.doesNotMatch(markup,/<script>/);
  assert.doesNotMatch(markup,/<img/);
  assert.match(markup,/&lt;script&gt;/);
});
