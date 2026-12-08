// @ts-check
import assert from "node:assert/strict";
import test from "node:test";
import {
  createInitialState,
  reduceAddReading,
  reduceLoadSample,
  reduceRemoveMachine,
  healFutureReadings,
  reduceSimulateDays,
  reduceUndoReading,
  reduceUpsertMachine,
} from "../../public/js/store.js";

const SAMPLE = [
  {
    id: "m1",
    name: "VMC 1",
    machine_class: "medium_rigid",
    rated_current_a: 25,
    criticality: { bottleneck: true, has_standby: false, downtime_cost_per_hour: 5500 },
    drift: { vibration_per_day: 0.1, bearing_temp_per_day: 1.0, current_per_day: 0.2, hours_per_day: 10 },
    readings: [{ timestamp: "2026-12-01T10:00:00Z", mode: "meter", vibration_rms: 2.0, bearing_temp_c: 55, current_a: 20, hours_since_service: 100 }],
  },
];

test("store reducers manage sample load, reading add/undo, and +7d sim", () => {
  const s1 = reduceLoadSample(createInitialState(), SAMPLE);
  assert.equal(s1.onboarded, true);
  const s2 = reduceAddReading(s1, "m1", { timestamp: "2026-12-02T10:00:00Z", mode: "quick_check" }, true);
  assert.equal(s2.readingsByMachine.m1.length, 2);
  assert.deepEqual(s2.pendingSyncIds, ["m1"]);
  const s3 = reduceUndoReading(s2);
  assert.equal(s3.readingsByMachine.m1.length, 1);
  const s4 = reduceSimulateDays(s3, 7);
  assert.equal(s4.readingsByMachine.m1[1].vibration_rms, 2.7);
});

test("store reducers upsert and remove machines", () => {
  const s1 = reduceLoadSample(createInitialState(), SAMPLE);
  const s2 = reduceUpsertMachine(s1, { id: "m2", name: "Pump", machine_class: "small_motor", rated_current_a: 5 });
  assert.equal(s2.machines.length, 2);
  const s3 = reduceRemoveMachine(s2, "m2");
  assert.equal(s3.machines.length, 1);
});

test("simulating weeks never dates a reading in the future (API rejects > 1 day ahead)", () => {
  let st = reduceLoadSample(createInitialState(), SAMPLE);
  const lastTs = st.readingsByMachine.m1.at(-1).timestamp;
  for (let i = 0; i < 4; i += 1) st = reduceSimulateDays(st, 7);
  const ts = st.readingsByMachine.m1.map((r) => new Date(r.timestamp).getTime());
  assert.equal(new Date(ts.at(-1)).toISOString(), new Date(lastTs).toISOString());
  assert.ok(ts.every((t, i) => i === 0 || t - ts[i - 1] === 7 * 864e5 || ts[i - 1] < t), "readings stay in time order");
  assert.equal(st.readingsByMachine.m1.length, 5);
});

test("healFutureReadings shifts future-dated history back to now and keeps spacing", () => {
  const now = Date.parse("2026-12-08T10:00:00Z");
  const st = { readingsByMachine: { a: [{ timestamp: "2026-12-14T10:00:00Z" }, { timestamp: "2026-12-21T10:00:00Z" }], b: [{ timestamp: "2026-12-01T10:00:00Z" }] } };
  const out = healFutureReadings(st, now);
  assert.deepEqual(out.readingsByMachine.a.map((r) => r.timestamp), ["2026-12-01T10:00:00.000Z", "2026-12-08T10:00:00.000Z"]);
  assert.deepEqual(out.readingsByMachine.b, st.readingsByMachine.b);
  assert.deepEqual(healFutureReadings({ readingsByMachine: { c: [] } }, now).readingsByMachine.c, []);
});
