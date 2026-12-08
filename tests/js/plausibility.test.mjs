// @ts-check
import assert from "node:assert/strict";
import test from "node:test";
import { checkPlausibility, isValidLimits, parseReadingsCsv } from "../../public/js/plausibility.js";

/** @type {(k: string, v?: Record<string, string | number>) => string} */
const tr = (k, v = {}) => `${k}:${v.val ?? ""}`;

test("checkPlausibility detects unit mistakes and zero current", () => {
  const hints = checkPlausibility({ vibration_rms: 45, bearing_temp_c: 140, ambient_temp_c: 55, current_a: 0 }, tr);
  assert.equal(hints.length, 4);
  assert.equal(checkPlausibility({ vibration_rms: 2.1, bearing_temp_c: 65, ambient_temp_c: 32, current_a: 15 }, tr).length, 0);
});

test("isValidLimits validates strict ascending bounds up to 50", () => {
  assert.equal(isValidLimits(1.4, 2.8, 4.5), true);
  assert.equal(isValidLimits(2.8, 2.8, 4.5), false);
  assert.equal(isValidLimits(1.0, 2.0, 55), false);
});

test("parseReadingsCsv imports valid rows and reports line-numbered errors", () => {
  const csv = [
    "machine_name,timestamp,vibration_rms,bearing_temp_c,ambient_temp_c,current_a,hours_since_service",
    "VMC 1,2026-12-07T10:00:00Z,2.4,60,32,20,1000",
    "Unknown,2026-12-07T10:00:00Z,2.4",
    "VMC 1,bad-date,2.4",
    "VMC 1,2026-12-07T10:00:00Z,99",
  ].join("\n");
  const { imported, errors } = parseReadingsCsv(csv, [{ id: "vmc-1", name: "VMC 1" }]);
  assert.equal(imported.length, 1);
  assert.equal(imported[0].machineId, "vmc-1");
  assert.equal(errors.length, 3);
  assert.match(errors[0], /^Line 3:/);
  assert.match(errors[1], /^Line 4:/);
  assert.match(errors[2], /^Line 5:/);
});
