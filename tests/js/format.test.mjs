// @ts-check
import assert from "node:assert/strict";
import test from "node:test";
import {
  formatNum,
  formatShortDate,
  formatTrendSummary,
  formatVerdict,
  formatWorkOrderText,
  verdictIcon,
} from "../../public/js/format.js";

/** @type {(k: string, v?: Record<string, string | number>) => string} */
const tr = (k, v = {}) => {
  /** @type {Record<string, string>} */
  const map = {
    verdict_HEALTHY: "Healthy",
    verdict_STOP_NOW: "Stop now",
    trend_stable: "Stable",
    trend_need_more: "Need more readings",
    trend_beyond: "Slow rise",
    trend_worsening_d: "Zone D",
    days_to_next: `~${v.days} days to zone ${v.zone}`,
    wo_title: "Work Order",
    wo_hours: `Estimated time: ${v.hours} h`,
    wo_parts: "Parts needed",
  };
  return map[k] || k;
};

test("formatVerdict and verdictIcon return icon plus label", () => {
  assert.equal(verdictIcon("STOP_NOW"), "⛔");
  assert.equal(formatVerdict("HEALTHY", tr), "✅ Healthy");
  assert.equal(formatVerdict("STOP_NOW", tr), "⛔ Stop now");
});

test("formatTrendSummary handles all trend states", () => {
  assert.equal(formatTrendSummary(null, tr), "Need more readings");
  assert.equal(formatTrendSummary({ status: "stable" }, tr), "Stable");
  assert.equal(formatTrendSummary({ status: "beyond_horizon" }, tr), "Slow rise");
  assert.equal(
    formatTrendSummary({ status: "worsening", days_to_next_zone: 6, next_zone: "D" }, tr),
    "~6 days to zone D"
  );
  assert.equal(formatTrendSummary({ status: "worsening", days_to_next_zone: null }, tr), "Zone D");
});

test("formatNum, formatShortDate, and formatWorkOrderText format cleanly", () => {
  assert.equal(formatNum(null), "—");
  assert.equal(formatNum(2.456, 2), "2.46");
  assert.ok(formatShortDate("2026-12-07T10:00:00Z", "en").length > 0);
  const txt = formatWorkOrderText(
    { machine_name: "VMC 1", steps: [{ id: "S1", kind: "safety", text: "Stop" }], est_hours: 2, parts: ["Grease"] },
    tr
  );
  assert.match(txt, /VMC 1/);
  assert.match(txt, /S1\. Stop/);
  assert.match(txt, /Grease/);
});
