// @ts-check
import assert from "node:assert/strict";
import test from "node:test";
import { ICON_DEFS, hasIcon } from "../../public/js/icons.js";
import {
  computeFleetStats,
  filterFleetMachines,
  getTabTargetIndex,
  groupWorkOrderSteps,
  navigate,
  toggleFilter,
} from "../../public/js/router.js";

test("navigate updates hash when changed and re-renders when unchanged", () => {
  let hash = "#/fleet", renders = 0;
  navigate("#/week", hash, (h) => { hash = h; }, () => { renders += 1; });
  assert.equal(hash, "#/week");
  assert.equal(renders, 0);
  navigate("#/fleet", "#/fleet", () => { throw new Error("should not set hash"); }, () => { renders += 1; });
  assert.equal(renders, 1);
});

test("getTabTargetIndex handles arrow, home, and end keys", () => {
  assert.equal(getTabTargetIndex(0, 4, "ArrowRight"), 1);
  assert.equal(getTabTargetIndex(3, 4, "ArrowRight"), 0);
  assert.equal(getTabTargetIndex(0, 4, "ArrowLeft"), 3);
  assert.equal(getTabTargetIndex(2, 4, "Home"), 0);
  assert.equal(getTabTargetIndex(1, 4, "End"), 3);
  assert.equal(getTabTargetIndex(0, 4, "Enter"), null);
});

test("fleet stats, filter toggle, and verdict filter work deterministically", () => {
  const machines = [{ id: "m1" }, { id: "m2" }, { id: "m3" }];
  const assessments = {
    m1: { verdict: "STOP_NOW", health: 20 },
    m2: { verdict: "WATCH", health: 80 },
    m3: { verdict: "HEALTHY", health: 100 },
  };
  const stats = computeFleetStats(machines, assessments);
  assert.equal(stats.total, 3);
  assert.equal(stats.avgHealth, 67);
  assert.equal(stats.counts.STOP_NOW, 1);
  assert.equal(toggleFilter(null, "WATCH"), "WATCH");
  assert.equal(toggleFilter("WATCH", "WATCH"), null);
  assert.deepEqual(filterFleetMachines(machines, assessments, "WATCH").map((m) => m.id), ["m2"]);
});

test("computeFleetStats never calls an unchecked machine healthy", () => {
  const stats = computeFleetStats([{ id: "new" }, { id: "m1" }], { m1: { verdict: "WATCH", health: 70 } });
  assert.equal(stats.unchecked, 1);
  assert.equal(stats.counts.HEALTHY, 0);
  assert.equal(stats.avgHealth, 70);
  assert.equal(computeFleetStats([{ id: "new" }], {}).avgHealth, null);
  assert.deepEqual(filterFleetMachines([{ id: "new" }], {}, "HEALTHY"), []);
});

test("groupWorkOrderSteps groups S1-S4/checks/tasks/C1-C2 cleanly and icons exist", () => {
  const steps = [
    { id: "S1", kind: "safety", text: "Stop" },
    { id: "CHK-1", kind: "check", text: "Inspect" },
    { id: "TSK-1", kind: "task", text: "Fix" },
    { id: "C1", kind: "closing", text: "Clear" },
  ];
  const groups = groupWorkOrderSteps(steps);
  assert.equal(groups.length, 4);
  assert.equal(groups[0].labelKey, "wo_group_safety");
  for (const name of Object.keys(ICON_DEFS)) assert.equal(hasIcon(name), true);
  assert.equal(hasIcon("nonexistent"), false);
});
