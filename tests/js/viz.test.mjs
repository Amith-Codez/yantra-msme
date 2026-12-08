// @ts-check
import assert from "node:assert/strict";
import test from "node:test";
import { lastDelta, meterSeries, sparkPoints, ticksFilled } from "../../public/js/components/sparks.js";
import { gaugeMetrics, zoneFraction } from "../../public/js/components/zone-gauge.js";
import { relDays } from "../../public/js/why.js";

const B = { ab: 1.4, bc: 2.8, cd: 4.5 };

test("zoneFraction puts each ISO zone in its own quarter of the dial", () => {
  assert.equal(zoneFraction(0, B), 0);
  assert.equal(zoneFraction(1.4, B), 0.25);
  assert.equal(zoneFraction(2.8, B), 0.5);
  assert.equal(zoneFraction(4.5, B), 0.75);
  assert.equal(zoneFraction(99, B), 1);
  assert.equal(zoneFraction(-3, B), 0);
  assert.ok(zoneFraction(5.2, B) > 0.75 && zoneFraction(5.2, B) < 1);
});

test("zoneFraction is monotonic in vibration", () => {
  let prev = -1;
  for (let v = 0; v <= 8; v += 0.1) { const f = zoneFraction(v, B); assert.ok(f >= prev); prev = f; }
});

test("meterSeries keeps only meter vibration values, oldest first, capped", () => {
  const rs = [{ mode: "meter", vibration_rms: 1 }, { mode: "quick_check", vibration_rms: null }, { mode: "meter", vibration_rms: 2 }, { mode: "meter", vibration_rms: null }];
  assert.deepEqual(meterSeries(rs), [1, 2]);
  assert.deepEqual(meterSeries(Array.from({ length: 12 }, (_, i) => ({ mode: "meter", vibration_rms: i })), 3), [9, 10, 11]);
});

test("sparkPoints and lastDelta handle short and flat series", () => {
  assert.equal(sparkPoints([1], 80, 20), "");
  assert.equal(sparkPoints([2, 2], 80, 20).split(" ").length, 2);
  assert.equal(lastDelta([1]), null);
  assert.equal(lastDelta([1.2, 2.04]), 0.8);
  assert.equal(lastDelta([3, 2.5]), -0.5);
});

test("ticksFilled clamps to 0..n and handles zero capacity", () => {
  assert.equal(ticksFilled(0, 4), 0);
  assert.equal(ticksFilled(2, 4), 5);
  assert.equal(ticksFilled(9, 4), 10);
  assert.equal(ticksFilled(3, 0), 0);
});

test("relDays says today / yesterday / N days ago", () => {
  const tr = (/** @type {string} */ k, /** @type {any} */ v) => (v ? `${k}:${v.days}` : k);
  assert.equal(relDays(0, tr), "when_today");
  assert.equal(relDays(1, tr), "when_yesterday");
  assert.equal(relDays(5, tr), "when_days_ago:5");
});

test("gaugeMetrics reads the latest meter reading and motor load", () => {
  const m = { rated_current_a: 10 }, a = { trend: { days_to_next_zone: 4 } };
  const rs = [{ mode: "meter", vibration_rms: 2, bearing_temp_c: 60, current_a: 12 }, { mode: "quick_check", vibration_rms: null }];
  assert.deepEqual(gaugeMetrics(rs, m, a), { vib: 2, temp: 60, load: 120, days: 4 });
  assert.deepEqual(gaugeMetrics([], m, null), { vib: null, temp: null, load: null, days: null });
});

test("topFaultId returns the first (highest-priority) fault or null", async () => {
  const { topFaultId } = await import("../../public/js/components/verdict-card.js");
  assert.equal(topFaultId(null), null);
  assert.equal(topFaultId({ faults: [] }), null);
  assert.equal(topFaultId({ faults: [{ fault_id: "bearing_failure" }, { fault_id: "lubrication" }] }), "bearing_failure");
});

test("toLoadError separates rate limiting from other failures", async () => {
  const { toLoadError } = await import("../../public/js/components/load-error.js");
  assert.deepEqual(toLoadError({ status: 429 }), { error: "rate" });
  assert.deepEqual(toLoadError({ status: 503 }), { error: "load" });
  assert.deepEqual(toLoadError(null), { error: "load" });
});
