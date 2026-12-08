// @ts-check
/** Pure routing, fleet stats, filter, tab keyboard & work-order grouping. */
/** @typedef {Record<string, any>} S */

/** @param {string} target @param {string} cur @param {(h: string) => void} setH @param {() => void} onSame */
export function navigate(target, cur, setH, onSame) { if (cur === target) onSame(); else setH(target); }

/** @param {number} cur @param {number} n @param {string} key @returns {number | null} */
export function getTabTargetIndex(cur, n, key) {
  if (n <= 0) return null;
  if (key === "ArrowRight") return (cur + 1) % n;
  if (key === "ArrowLeft") return (cur - 1 + n) % n;
  return key === "Home" ? 0 : key === "End" ? n - 1 : null;
}

/** @param {string | null} act @param {string} clicked @returns {string | null} */
export const toggleFilter = (act, clicked) => (act === clicked ? null : clicked);

/** @param {S[]} ms @param {S} as @returns {{ total: number, avgHealth: number, counts: Record<string, number>, stopMachines: S[] }} */
export function computeFleetStats(ms, as) {
  /** @type {Record<string, number>} */
  const counts = { STOP_NOW: 0, FIX_THIS_WEEK: 0, WATCH: 0, HEALTHY: 0 };
  let unchecked = 0;
  /** @type {S[]} */
  const stopMachines = [];
  let sum = 0, n = 0;
  for (const m of ms) {
    const a = as[m.id] || null;
    if (!a) { unchecked += 1; continue; }
    counts[a.verdict] += 1; if (a.verdict === "STOP_NOW") stopMachines.push(m);
    if (a && typeof a.health === "number") { sum += a.health; n += 1; }
  }
  return { total: ms.length, avgHealth: n > 0 ? Math.round(sum / n) : null, counts, stopMachines, unchecked };
}

/** @param {S[]} sorted @param {S} as @param {string | null} f */
export const filterFleetMachines = (sorted, as, f) => (!f ? sorted : sorted.filter((m) => as[m.id]?.verdict === f));

/** @param {Array<{ id: string, kind: string, text: string }>} steps */
export const groupWorkOrderSteps = (steps) =>
  [["safety", "wo_group_safety", "shield"], ["check", "wo_group_check", "check"], ["task", "wo_group_fix", "wrench"], ["closing", "wo_group_finish", "gauge"]]
    .map(([key, labelKey, iconName]) => ({ key, labelKey, iconName, steps: steps.filter((s) => s.kind === key) })).filter((g) => g.steps.length > 0);
