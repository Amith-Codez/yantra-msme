// @ts-check
/** Versioned localStorage state & pure reducers (key: yantra:v1). */
/** @typedef {Record<string, any>} S */
export const STORAGE_KEY = "yantra:v1";

/** @returns {S} */
export const createInitialState = () => ({ version: 1, onboarded: false, lang: "en", theme: "light", technicians: 2, windows: [], jobs: {}, machines: [], readingsByMachine: {}, assessmentsByMachine: {}, lastSaved: null, pendingSyncIds: [] });

/** @returns {S} */
export function loadState() {
  try { const p = JSON.parse(localStorage.getItem(STORAGE_KEY) || "null"); return p?.version === 1 ? healFutureReadings({ ...createInitialState(), ...p }, Date.now()) : createInitialState(); }
  catch { return createInitialState(); }
}

/** @param {S} st */
export function saveState(st) { try { localStorage.setItem(STORAGE_KEY, JSON.stringify(st)); } catch { /* ignore */ } }

/** @param {S} st @param {S[]} fleet @returns {S} */
export function reduceLoadSample(st, fleet) {
  const ms = fleet.map((i) => ({ id: i.id, name: i.name, machine_class: i.machine_class, rated_current_a: i.rated_current_a, criticality: i.criticality, drift: i.drift, custom_limits: i.custom_limits || null, baseline_vibration_rms: null, baseline_temp_rise_c: null }));
  /** @type {Record<string, any[]>} */
  const rbm = {}; for (const i of fleet) rbm[i.id] = i.readings || [];
  return { ...st, onboarded: true, machines: ms, readingsByMachine: rbm, assessmentsByMachine: {}, lastSaved: null, pendingSyncIds: [], jobs: {} };
}

/** @param {S} st @param {S} m @returns {S} */
export function reduceUpsertMachine(st, m) {
  const has = st.machines.some((x) => x.id === m.id);
  const machines = has ? st.machines.map((x) => (x.id === m.id ? m : x)) : [...st.machines, m];
  return { ...st, onboarded: true, machines, readingsByMachine: { ...st.readingsByMachine, [m.id]: st.readingsByMachine[m.id] || [] } };
}

/** @param {S} st @param {string} id @returns {S} */
export function reduceRemoveMachine(st, id) {
  const rbm = { ...st.readingsByMachine }, abm = { ...st.assessmentsByMachine };
  delete rbm[id]; delete abm[id];
  return { ...st, machines: st.machines.filter((m) => m.id !== id), readingsByMachine: rbm, assessmentsByMachine: abm };
}

/** @param {S} st @param {string} id @param {S} r @param {boolean} [off] @returns {S} */
export function reduceAddReading(st, id, r, off = false) {
  const pending = off ? Array.from(new Set([...st.pendingSyncIds, id])) : st.pendingSyncIds.filter((x) => x !== id);
  return { ...st, readingsByMachine: { ...st.readingsByMachine, [id]: [...(st.readingsByMachine[id] || []), r] }, lastSaved: { machineId: id, timestamp: r.timestamp }, pendingSyncIds: pending };
}

/** @param {S} st @returns {S} */
export function reduceUndoReading(st) {
  if (!st.lastSaved) return st;
  const { machineId, timestamp } = st.lastSaved, cur = st.readingsByMachine[machineId] || [];
  const idx = cur.findLastIndex((r) => r.timestamp === timestamp);
  if (idx === -1) return { ...st, lastSaved: null };
  return { ...st, readingsByMachine: { ...st.readingsByMachine, [machineId]: [...cur.slice(0, idx), ...cur.slice(idx + 1)] }, lastSaved: null };
}

const r1 = (/** @type {number} */ v) => Math.round(v * 10) / 10;

/** @param {S} m @param {S[]} hist @param {number} days */
function nextDrift(m, hist, days) {
  const l = hist[hist.length - 1], d = m.drift;
  if (!d || !l || l.mode !== "meter") return null;
  const cl = (/** @type {number} */ v, /** @type {number} */ hi) => Math.min(hi, Math.max(0, r1(v)));
  return { ...l, timestamp: l.timestamp,
    vibration_rms: cl((l.vibration_rms || 0) + d.vibration_per_day * days, 50), bearing_temp_c: cl((l.bearing_temp_c || 45) + d.bearing_temp_per_day * days, 150),
    current_a: cl((l.current_a || m.rated_current_a) + d.current_per_day * days, 2e3), hours_since_service: Math.round((l.hours_since_service || 0) + d.hours_per_day * days) };
}

/** Move every reading `ms` milliseconds earlier (pure). @param {S[]} hist @param {number} ms */
const shiftBack = (hist, ms) => hist.map((r) => ({ ...r, timestamp: new Date(new Date(r.timestamp).getTime() - ms).toISOString() }));

/** "A week passes": history moves `days` back and the drifted reading takes the latest real time, so no reading is ever dated in the future
 * (the API rejects readings more than a day ahead). @param {S} st @param {number} [days] @returns {S} */
export function reduceSimulateDays(st, days = 7) {
  const rbm = { ...st.readingsByMachine };
  for (const m of st.machines) { const h = rbm[m.id] || [], nxt = nextDrift(m, h, days); if (nxt) rbm[m.id] = [...shiftBack(h, days * 864e5), nxt]; }
  return { ...st, readingsByMachine: rbm, lastSaved: null };
}

/** Repair stored data from older versions whose simulated readings were dated in the future: shift that machine's history back so
 * its latest reading is `now`, keeping the spacing between readings (pure). @param {S} st @param {number} now epoch ms @returns {S} */
export function healFutureReadings(st, now) {
  const rbm = { ...st.readingsByMachine };
  for (const [id, h] of Object.entries(rbm)) {
    const latest = Math.max(...h.map((r) => new Date(r.timestamp).getTime()).filter(Number.isFinite));
    if (latest > now) rbm[id] = shiftBack(h, latest - now);
  }
  return { ...st, readingsByMachine: rbm };
}

/** Move a job to a planner column; "todo" is the default, so it is stored as no entry. @param {S} st @param {string} key @param {string} col @returns {S} */
export function reduceSetJobStatus(st, key, col) {
  const jobs = { ...(st.jobs || {}) };
  if (col === "doing" || col === "done") jobs[key] = col; else delete jobs[key];
  return { ...st, jobs };
}
