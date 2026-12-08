// @ts-check
import assert from "node:assert/strict";
import test from "node:test";
import { boardSummary, buildBoard, jobKey, nextCol, planJobs } from "../../public/js/board.js";
import { createInitialState, reduceSetJobStatus } from "../../public/js/store.js";

const tk = (/** @type {string} */ m, /** @type {string} */ id, h = 1) => ({ machine_id: m, task_id: id, est_hours: h, title: { en: id } });
const PLAN = {
  immediate: [tk("m1", "bearing", 2)],
  windows: [
    { id: "w2", start: "2026-12-10T08:00:00Z", tasks: [tk("m3", "belt", 1)] },
    { id: "w1", start: "2026-12-09T08:00:00Z", tasks: [tk("m2", "lube", 0.5)] },
  ],
  unplaced: [{ task: tk("m4", "align", 3), reason: "no_capacity", extra_hours_needed: 3 }],
};

test("planJobs orders stop-now first, then slots by time, then jobs without a slot", () => {
  const jobs = planJobs(PLAN);
  assert.deepEqual(jobs.map((j) => j.key), ["m1:bearing", "m2:lube", "m3:belt", "m4:align"]);
  assert.deepEqual(jobs.map((j) => j.when.kind), ["now", "slot", "slot", "unplaced"]);
  assert.equal(jobs[3].when.extra, 3);
  assert.deepEqual(planJobs(null), []);
  assert.deepEqual(planJobs({}), []);
});

test("buildBoard places jobs by saved status and ignores unknown values", () => {
  const cols = buildBoard(planJobs(PLAN), { "m2:lube": "doing", "m3:belt": "done", "m4:align": "bogus", "gone:job": "done" });
  assert.deepEqual(cols.todo.map((j) => j.key), ["m1:bearing", "m4:align"]);
  assert.deepEqual(cols.doing.map((j) => j.key), ["m2:lube"]);
  assert.deepEqual(cols.done.map((j) => j.key), ["m3:belt"]);
});

test("boardSummary counts done jobs and hours still to do", () => {
  const s = boardSummary(buildBoard(planJobs(PLAN), { "m3:belt": "done" }));
  assert.deepEqual(s, { total: 4, done: 1, hoursLeft: 5.5, pct: 25 });
  assert.equal(boardSummary(buildBoard([], {})).pct, 0);
});

test("nextCol walks To do -> In progress -> Done -> To do", () => {
  assert.equal(nextCol("todo"), "doing");
  assert.equal(nextCol("doing"), "done");
  assert.equal(nextCol("done"), "todo");
  assert.equal(jobKey(tk("a", "b")), "a:b");
});

test("reduceSetJobStatus stores doing/done and clears back to todo", () => {
  let st = createInitialState();
  assert.deepEqual(st.jobs, {});
  st = reduceSetJobStatus(st, "m1:x", "doing");
  st = reduceSetJobStatus(st, "m2:y", "done");
  assert.deepEqual(st.jobs, { "m1:x": "doing", "m2:y": "done" });
  st = reduceSetJobStatus(st, "m1:x", "todo");
  assert.deepEqual(st.jobs, { "m2:y": "done" });
  assert.deepEqual(reduceSetJobStatus({ ...st, jobs: undefined }, "k", "weird").jobs, {});
});
