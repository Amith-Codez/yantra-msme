// @ts-check
/** App bootstrap, router, state & offline sync. */
/** @typedef {Record<string, any>} S */
import { fetchMachineClasses, fetchSampleFleet, postAssess, postExplain, postPlan, postWorkOrder } from "./api.js";
import { followJob } from "./components/job-board.js";
import { renderShell } from "./components/shell.js";
import { toLoadError } from "./components/load-error.js";
import { offerTourOnce, startTour } from "./components/tour.js";
import { showToast } from "./components/toast.js";
import { formatVerdictText } from "./format.js";
import { loadLanguage, t } from "./i18n.js";
import { navigate } from "./router.js";
import { createInitialState, loadState, reduceAddReading, reduceLoadSample, reduceRemoveMachine, reduceSetJobStatus, reduceSimulateDays, reduceUndoReading, reduceUpsertMachine, saveState } from "./store.js";
import { openCheckSheet } from "./views/check.js";
import { renderFleetView } from "./views/fleet.js";
import { renderMachineView } from "./views/machine.js";
import { renderSettingsView } from "./views/settings.js";
import { renderWeekView } from "./views/week.js";
import { renderWorkOrderView } from "./views/workorder.js";

let st = loadState(), woLang = st.lang, setTab = "machines", macTab = "readings";
/** @type {string | null} */
let flt = null;
/** @type {S[]} */
let cls = [];
/** @type {S | null} */
let plan = null, wo = null;

const byId = (/** @type {string} */ id) => st.machines.find((x) => x.id === id), rdOf = (/** @type {string} */ id) => st.readingsByMachine[id] || [];
const segOf = (/** @type {string} */ s) => (s === "welcome" ? "fleet" : s);
const go = (/** @type {string} */ h) => navigate(h, window.location.hash, (x) => { window.location.hash = x; }, render);
const commit = (/** @type {S} */ nxt) => { st = nxt; saveState(st); document.documentElement.dataset.theme = st.theme; renderShell(st, segOf((window.location.hash || "#/fleet").split("/")[1] || "fleet"), acts()); };
const refresh1 = async (/** @type {string} */ id) => {
  const m = byId(id), r = rdOf(id);
  if (!m || !r.length) return null;
  const res = await postAssess(m, r);
  commit({ ...st, assessmentsByMachine: { ...st.assessmentsByMachine, [id]: res }, pendingSyncIds: st.pendingSyncIds.filter((x) => x !== id) });
  return res;
};
const refreshAll = () => Promise.all(st.machines.map((m) => refresh1(m.id).catch(() => null)));
/** @param {string} [id] */
const chk = (id) => openCheckSheet(st, id, async (mId, rd) => {
  commit(reduceAddReading(st, mId, rd, false));
  try { const r = await refresh1(mId); if (r) showToast(`${r.machine_name}: ${formatVerdictText(r.verdict, t)}`); }
  catch { commit({ ...st, pendingSyncIds: [...new Set([...st.pendingSyncIds, mId])] }); showToast(t("offline_saved")); }
  render();
});

async function loadPlan() {
  const items = st.machines.filter((m) => rdOf(m.id).length).map((m) => ({ machine: m, readings: rdOf(m.id) }));
  plan = items.length ? await postPlan(items, st.windows, st.technicians).catch(toLoadError) : { immediate: [], windows: [], unplaced: [] };
  render();
}

/** @type {Record<string, S>} AI explanations, keyed so a new reading or language asks again. */
const ins = {};
const insKey = (/** @type {string} */ id) => { const r = rdOf(id); return `${id}:${st.lang}:${r.length}:${r[r.length - 1]?.timestamp || ""}`; };
/** @param {string} id */
async function loadExplain(id) {
  const m = byId(id), r = rdOf(id), k = insKey(id);
  if (!m || !r.length || ins[k]) return;
  ins[k] = { pending: true };
  ins[k] = await postExplain(m, r, st.lang).catch(() => ({ source: "template" }));
  if ((window.location.hash || "").startsWith(`#/machine/${id}`)) render();
}

/** @param {string} id */
async function loadWO(id) {
  const m = byId(id), r = rdOf(id);
  if (m && r.length) { wo = null; render(); wo = await postWorkOrder(m, r, woLang).catch(toLoadError); render(); }
}

/** @param {string} id @param {number | null} v @param {number | null} tr */
async function setBase(id, v, tr) {
  const m = byId(id);
  if (!m) return;
  commit(reduceUpsertMachine(st, { ...m, baseline_vibration_rms: v, baseline_temp_rise_c: tr }));
  await refresh1(id); showToast(t("baseline_updated")); render();
}

/** Worst checked machine: the one the tour opens. */
const worstId = () => st.machines.filter((m) => st.assessmentsByMachine[m.id]).sort((a, b) => st.assessmentsByMachine[a.id].health - st.assessmentsByMachine[b.id].health)[0]?.id || "";
const tourCtx = () => ({ go, machineId: worstId, needsSample: () => !st.machines.length, loadSample: acts().onLoadSample });

const syncAct = (/** @type {(s: S) => S} */ fn, /** @type {string} */ msg) => async () => { commit(fn(st)); await refreshAll(); showToast(t(msg)); render(); };
const up = (/** @type {S} */ nxt, /** @type {string} */ msg = "") => { commit(nxt); if (msg) showToast(t(msg)); render(); };
const acts = () => ({
  onLang: async (/** @type {string} */ l) => { await loadLanguage(l); woLang = l; up({ ...st, lang: l }); },
  onTheme: (/** @type {string} */ th) => commit({ ...st, theme: th }),
  onLoadSample: async () => { flt = null; commit(reduceLoadSample(st, await fetchSampleFleet())); await refreshAll(); go("#/fleet"); },
  onAddOwn: () => { commit({ ...st, onboarded: true }); setTab = "machines"; go("#/settings"); },
  onOpenCheck: chk, onOpenMachine: (/** @type {string} */ id) => { macTab = "readings"; go(`#/machine/${id}`); },
  onFilter: (/** @type {string | null} */ f) => { flt = f; render(); },
  onSimulate: syncAct((s) => reduceSimulateDays(s, 7), "simulate_done"), onUndo: syncAct(reduceUndoReading, "undo_done"),
  onSetBaseline: setBase, onSaveMachine: (/** @type {S} */ m) => up(reduceUpsertMachine(st, m), "saved_ok"),
  onDeleteMachine: (/** @type {string} */ id) => up(reduceRemoveMachine(st, id)),
  onJobStatus: (/** @type {string} */ key, /** @type {string} */ col) => { up(reduceSetJobStatus(st, key, col)); showToast(t("board_moved", { col: t(`board_${col}`) })); followJob(key); },
  onTechChange: async (/** @type {number} */ n) => { commit({ ...st, technicians: n }); await loadPlan(); },
  onAddWindow: (/** @type {S} */ w) => up({ ...st, windows: [...st.windows, w] }),
  onRemoveWindow: (/** @type {string} */ id) => up({ ...st, windows: st.windows.filter((w) => w.id !== id) }),
  onImportRows: async (/** @type {S[]} */ rows) => { let n = st; for (const r of rows) n = reduceAddReading(n, r.machineId, r.reading, false); commit(n); await refreshAll(); render(); },
  onTour: () => startTour(tourCtx()), onRefresh: render, onReset: () => { flt = null; commit(createInitialState()); go("#/fleet"); },
});

/** @param {string} raw @param {string} param @param {S} a */
function pick(raw, param, a) {
  const woV = st.assessmentsByMachine[param]?.verdict || null, tb = (/** @type {(k: string) => void} */ onTab, /** @type {string} */ activeTab) => ({ ...a, activeTab, onTab });
  /** @type {Record<string, () => HTMLElement>} */
  const views = { week: () => renderWeekView(st, plan, { ...a, onRetry: () => { plan = null; render(); loadPlan(); } }),
    machine: () => { loadExplain(param); return renderMachineView(st, param, cls, { ...tb((k) => { macTab = k; render(); }, macTab), insight: ins[insKey(param)] }); },
    workorder: () => renderWorkOrderView(wo, woV, woLang, (l) => { woLang = l; loadWO(param); }, () => loadWO(param)),
    settings: () => renderSettingsView(st, cls, tb((k) => { setTab = k; render(); }, setTab)) };
  return (views[segOf(raw)] || (() => renderFleetView(st, flt, a)))();
}

function render() {
  const main = document.getElementById("main-content");
  if (!main) return;
  const a = acts(), [, raw = "fleet", param = ""] = (window.location.hash || "#/fleet").split("/");
  renderShell(st, segOf(raw), a); main.replaceChildren(pick(raw, param, a));
}

async function boot() {
  await loadLanguage(st.lang); cls = await fetchMachineClasses().catch(() => []); commit(st);
  if (st.onboarded && st.machines.length) await refreshAll();
  const onHash = () => { const [, seg, p] = (window.location.hash || "#/fleet").split("/"); if (seg === "week") loadPlan(); if (seg === "workorder" && p) loadWO(p); render(); };
  window.addEventListener("hashchange", onHash);
  window.addEventListener("online", () => { if (st.pendingSyncIds.length) refreshAll().then(render); });
  if ("serviceWorker" in navigator) navigator.serviceWorker.register("/sw.js").catch(() => null);
  onHash(); offerTourOnce(tourCtx());
}
boot();
