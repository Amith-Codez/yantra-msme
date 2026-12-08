// @ts-check
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { buildWhyItems, faultLabel, formatEvidence } from "../../public/js/why.js";

/** @param {string} lang */
function makeT(lang) {
  const dict = JSON.parse(readFileSync(new URL(`../../public/i18n/${lang}.json`, import.meta.url), "utf8"));
  return (/** @type {string} */ k, /** @type {Record<string, string | number>} */ vars = {}) => {
    let s = dict[k] || k;
    for (const [n, v] of Object.entries(vars)) s = s.replaceAll(`{${n}}`, String(v));
    return s;
  };
}

test("buildWhyItems formats zone, trend, baseline, and fault evidence without jargon", () => {
  const tr = makeT("en");
  const items = buildWhyItems({
    zone: "D",
    confidence: "high",
    trend: { status: "worsening", days_to_next_zone: 4, next_zone: "D" },
    baseline: { vibration_delta: 2.7, changed_from_baseline: true, temp_above_baseline: true },
    faults: [{ fault_id: "bearing_failure", evidence: [{ field: "zone_rank", value: 3 }, { field: "temp_level", value: "critical" }] }],
  }, tr);
  const texts = items.map((i) => i.text).join(" | ");
  assert.ok(!texts.includes("zone_rank") && !texts.includes("temp_level") && !texts.includes("Rule "));
  assert.ok(texts.includes("danger zone (D)"));
  assert.ok(texts.includes("about 4 days until zone D"));
  assert.ok(texts.includes("2.7 mm/s"));
  assert.ok(texts.includes("Likely bearing wear"));
  assert.deepEqual(items.map((i) => i.iconName), ["vibration", "trendUp", "vibration", "thermometer", "thermometer"]);
});

test("buildWhyItems translates cleanly in hi and mr and handles unknown fault fallback", () => {
  for (const lang of ["hi", "mr"]) {
    const tr = makeT(lang);
    const items = buildWhyItems({
      zone: "C",
      confidence: "low",
      trend: { status: "stable" },
      baseline: { changed_from_baseline: false, temp_above_baseline: false },
      faults: [{ fault_id: "overload", evidence: [{ field: "current_level", value: "overload" }] }],
    }, tr);
    assert.ok(items.length >= 4);
    for (const it of items) assert.ok(it.text.trim().length > 0 && !it.text.includes("why_") && !it.text.includes("ev_"));
  }
  const trEn = makeT("en");
  assert.equal(faultLabel("custom_gear_wear", trEn), "custom gear wear");
  assert.equal(formatEvidence({ field: "current_ratio", value: 1.3 }, trEn), trEn("ev_current_ratio"));
  const held = buildWhyItems({
    zone: "D",
    confidence: "high",
    held_by_measurement: { zone: "D", vibration_rms: 5.2, measured_at: "2026-12-07T09:00:00Z", days_ago: 1 },
    trend: { status: "stable" },
    faults: [],
  }, trEn);
  assert.ok(held.some((it) => it.iconName === "gauge" && it.text.includes("5.2 mm/s")));
});
