import test from "node:test";
import assert from "node:assert/strict";
import {
  escapeHTML,
  formatNumber,
  formatInteger,
  formatDate,
  humanize,
} from "../../src/eon/static/ui.js";

test("escapeHTML neutralizes text and attribute delimiters", () => {
  assert.equal(
    escapeHTML('<img src=x onerror="run()"> &'),
    "&lt;img src=x onerror=&quot;run()&quot;&gt; &amp;",
  );
});

test("formatNumber handles missing, invalid and decimal values", () => {
  assert.equal(formatNumber(null), "—");
  assert.equal(formatNumber("not-a-number"), "—");
  assert.equal(Number(formatNumber(1.236, 2)), 1.24);
});

test("formatInteger groups valid values and rejects invalid values", () => {
  assert.equal(Number(formatInteger(12500).replaceAll(",", "")), 12500);
  assert.equal(formatInteger(Number.NaN), "—");
});

test("formatDate returns a safe fallback for invalid dates", () => {
  assert.equal(formatDate("not a date"), "—");
  assert.notEqual(formatDate("2026-12-29T00:00:00Z"), "—");
});

test("humanize converts machine labels into readable text", () => {
  assert.equal(humanize("insufficient_temporal_span"), "Insufficient Temporal Span");
});
