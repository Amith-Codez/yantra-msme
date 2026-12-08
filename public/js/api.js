// @ts-check
/** JSON fetch wrapper with timeout & debounce. */
/** @typedef {Record<string, any>} S */
export class ApiError extends Error {
  /** @param {string} c @param {string} m @param {number} s */
  constructor(c, m, s) { super(m); this.code = c; this.status = s; }
}

/** @param {string} p @param {RequestInit} [o] @param {number} [ms] AI calls may try two providers, so they get longer. */
async function req(p, o = {}, ms = 10_000) {
  const c = new AbortController(), tm = setTimeout(() => c.abort(), ms);
  try {
    const r = await fetch(p, { ...o, signal: c.signal, headers: { "Content-Type": "application/json", ...(o.headers || {}) } }), d = await r.json().catch(() => null);
    if (!r.ok) { const e = d?.error || { code: "http_error", message: r.statusText }; throw new ApiError(e.code, e.message, r.status); }
    return d;
  } finally { clearTimeout(tm); }
}

/** @param {S} m */
function cleanM(m) {
  /** @type {S} */
  const out = { id: m.id, name: m.name, machine_class: m.machine_class, rated_current_a: m.rated_current_a, criticality: m.criticality || { bottleneck: false, has_standby: true, downtime_cost_per_hour: 0 } };
  for (const k of ["service_interval_hours", "custom_limits", "baseline_vibration_rms", "baseline_temp_rise_c"]) if (m[k] !== null && m[k] !== undefined) out[k] = m[k];
  return out;
}
const post = (/** @type {string} */ p, /** @type {S} */ b, ms = 10_000) => req(p, { method: "POST", body: JSON.stringify(b) }, ms);
/** @returns {Promise<S[]>} */
export const fetchSampleFleet = () => req("/api/sample-fleet"), fetchMachineClasses = () => req("/api/machine-classes");
/** @param {S} m @param {S[]} r @param {string} [now] */
export const postAssess = (m, r, now) => post("/api/assess", { machine: cleanM(m), readings: r, ...(now ? { now } : {}) });
/** @param {Array<{ machine: S, readings: S[] }>} its @param {S[] | null} wins @param {number} techs */
export const postPlan = (its, wins, techs) => post("/api/plan", { machines: its.map((i) => ({ machine: cleanM(i.machine), readings: i.readings })), windows: wins?.length ? wins : null, technicians: techs });
/** @param {S} m @param {S[]} r @param {string} lang */
export const postWorkOrder = (m, r, lang) => post("/api/workorder", { machine: cleanM(m), readings: r, lang }, 25_000);
/** AI explanation of the rules-engine verdict (source "template" means: use the built-in lines). @param {S} m @param {S[]} r @param {string} lang */
export const postExplain = (m, r, lang) => post("/api/explain", { machine: cleanM(m), readings: r, lang }, 25_000);
/** @param {string} text @param {string} lang @param {string[]} fleet_names */
export const postParseVoice = (text, lang, fleet_names) => post("/api/parse-voice", { text, lang, fleet_names });

/** @template {(...args: any[]) => any} F @param {F} fn @param {number} [ms] @returns {(...args: Parameters<F>) => void} */
export function debounce(fn, ms = 250) {
  /** @type {ReturnType<typeof setTimeout> | null} */
  let tId = null;
  return (...args) => { if (tId) clearTimeout(tId); tId = setTimeout(() => fn(...args), ms); };
}
