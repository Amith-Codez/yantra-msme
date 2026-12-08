import { test } from "node:test";
import assert from "node:assert/strict";
import { TOUR_STEPS, tourSteps } from "../../public/js/components/tour.js";

test("tour: every step has text keys, a target and a route", () => {
  for (const s of TOUR_STEPS) {
    assert.match(s.title, /^tour_\d_t$/);
    assert.match(s.body, /^tour_\d_b$/);
    assert.ok(s.spot.length > 0);
    assert.ok(s.hash("m1").startsWith("#/"));
  }
  assert.equal(TOUR_STEPS[1].hash("m1"), "#/machine/m1");
});

test("tour: machine steps are skipped when no machine has been checked", () => {
  assert.equal(tourSteps(true).length, TOUR_STEPS.length);
  assert.ok(tourSteps(false).every((s) => !s.needsId));
  assert.equal(tourSteps(false).length, 2);
});
