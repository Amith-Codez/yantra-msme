// @ts-check
/** Control Room Fleet bento dashboard and toggle filter grid. */
/** @typedef {Record<string, any>} S */
import { confirmAction } from "../components/bottom-sheet.js";
import { renderHealthRing } from "../components/health-ring.js";
import { renderVerdictBar } from "../components/sparks.js";
import { renderVerdictCard } from "../components/verdict-card.js";
import { el } from "../dom.js";
import { getActiveLang, t } from "../i18n.js";
import { icon } from "../icons.js";
import { renderWelcomeView } from "./welcome.js";
import { computeFleetStats, filterFleetMachines, toggleFilter } from "../router.js";

const pri = (/** @type {S | undefined} */ a) => (a?.risk ? a.risk.priority : -1);
const daysOf = (/** @type {S | undefined} */ a) => (a?.trend?.days_to_next_zone ?? 1e9);
const sortM = (/** @type {S[]} */ ms, /** @type {S} */ as) => [...ms].sort((a, b) => pri(as[b.id]) - pri(as[a.id]) || daysOf(as[a.id]) - daysOf(as[b.id]) || a.name.localeCompare(b.name));
const sumLine = (/** @type {S} */ st) => (st.unchecked === st.total ? t(st.total === 1 ? "fleet_summary_unchecked_one" : "fleet_summary_unchecked", { n: st.total }) : st.counts.STOP_NOW ? t("fleet_summary_stop", { stop: st.counts.STOP_NOW, fix: st.counts.FIX_THIS_WEEK })
  : st.counts.FIX_THIS_WEEK ? t("fleet_summary_fix", { fix: st.counts.FIX_THIS_WEEK, watch: st.counts.WATCH }) : t("fleet_summary_ok", { total: st.total }));

/** @param {S} stats @param {S} acts @param {S} state */
function hdr(stats, acts, state) {
  const loc = { hi: "hi-IN", mr: "mr-IN", en: "en-IN" }[getActiveLang()] || "en-IN";
  const today = new Date().toLocaleDateString(loc, { weekday: "short", day: "numeric", month: "short" }), tools = el("div", { className: "fleet-tools" });
  const icB = (/** @type {string} */ k, /** @type {string} */ i, /** @type {() => void} */ fn) => el("button", { type: "button", className: "btn-ghost btn-tool", onClick: fn }, icon(i, 16), el("span", {}, t(k)));
  if (state.machines.some((m) => m.drift)) tools.append(icB("simulate_7d", "play", acts.onSimulate));
  if (state.lastSaved) tools.append(icB("undo_btn", "undo", acts.onUndo));
  if (!state.machines.some((m) => m.drift)) tools.append(icB("try_sample_short", "fleet", async () => { if (await confirmAction(t("sample_replace_title"), t("sample_replace_body"), t("sample_replace_ok"))) acts.onLoadSample(); }));
  return el("div", { className: "stack-sm" },
    el("div", { className: "fleet-title-row" }, el("div", { className: "fleet-title-group" }, el("h1", {}, t("shop_floor_heading")), el("span", { className: "fleet-date muted" }, today)), tools),
    el("p", { className: "muted" }, sumLine(stats)));
}

/** @param {S} stats @param {string | null} act @param {(v: string | null) => void} onF */
function bento(stats, act, onF) {
  const c = stats.counts, avgV = ["STOP_NOW", "FIX_THIS_WEEK", "WATCH"].find((v) => c[v]) || "HEALTHY";
  const ring = stats.avgHealth === null ? el("span", { className: "ring-empty ring-empty-lg", "aria-hidden": "true" }, "—") : renderHealthRing(stats.avgHealth, avgV, { size: 64, stroke: 6 });
  const h = el("div", { className: "bento-tile bento-health" }, ring,
    el("div", { className: "stack-sm bento-health-meta" }, el("span", { className: "caps" }, t("fleet_avg_health")), el("strong", { className: "muted" }, t(stats.total === 1 ? "fleet_count_one" : "fleet_count", { n: stats.total })),
      renderVerdictBar(c, t("vbar_aria", { stop: c.STOP_NOW, fix: c.FIX_THIS_WEEK, watch: c.WATCH, ok: c.HEALTHY }))));
  const tiles = ["STOP_NOW", "FIX_THIS_WEEK", "WATCH", "HEALTHY"].map((v) => el("button", {
    type: "button", className: "bento-tile filter-tile", "aria-pressed": act === v ? "true" : "false", onClick: () => onF(toggleFilter(act, v)),
  }, el("div", { className: "row" }, el("span", { className: "status-dot", dataset: { verdict: v } }), el("span", { className: "caps" }, t(`verdict_${v}`))), el("span", { className: "tile-val num" }, `${c[v] || 0}`)));
  return el("div", { className: "bento-row" }, h, el("div", { className: "bento-counters" }, ...tiles));
}

/** @param {S} state @param {string | null} activeFilter @param {S} acts */
export function renderFleetView(state, activeFilter, acts) {
  const ms = state.machines, as = state.assessmentsByMachine;
  if (!ms.length) return renderWelcomeView(state, acts);
  const sorted = sortM(ms, as), stats = computeFleetStats(ms, as), s0 = stats.stopMachines[0];
  const stopEl = el("div", { "aria-live": "polite" }, s0
    ? el("div", { className: "alert-chip" }, icon("alert", 16), el("span", {}, t("alert_must_stop", { names: stats.stopMachines.map((m) => m.name).join(", ") })), el("a", { href: `#/workorder/${s0.id}` }, `${t("danger_view_btn")} →`)) : null);
  const grid = el("div", { className: "fleet-grid grid-fade" }, ...filterFleetMachines(sorted, as, activeFilter)
    .map((m) => renderVerdictCard(m, as[m.id] || null, { readings: state.readingsByMachine[m.id], onCheck: acts.onOpenCheck, onOpen: acts.onOpenMachine })));
  return el("section", { className: "stack fleet-stack" }, hdr(stats, acts, state), stopEl, bento(stats, activeFilter, acts.onFilter), grid);
}
