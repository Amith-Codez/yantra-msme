// @ts-check
/** Machine detail view: 2-col hero + full chart above 4 ARIA tabs. */
/** @typedef {Record<string, any>} S */
import { renderAiBrief } from "../components/ai-brief.js";
import { renderCostCard } from "../components/cost-card.js";
import { renderCrumbs } from "../components/crumbs.js";
import { renderHealthRing } from "../components/health-ring.js";
import { renderTabs } from "../components/tabs.js";
import { renderZoneGauge } from "../components/zone-gauge.js";
import { renderReadingsTable, renderTrendChart, renderZoneLegend } from "../components/trend-chart.js";
import { el } from "../dom.js";
import { formatNum, formatTrendSummary, formatVerdictText } from "../format.js";
import { t } from "../i18n.js";
import { icon } from "../icons.js";
import { buildWhyItems, faultLabel } from "../why.js";

const isSet = (/** @type {unknown} */ v) => v !== null && v !== undefined;
/** @param {S} m @param {S[]} cls */
const boundsOf = (m, cls) => (m.custom_limits ? m.custom_limits : (() => { const c = cls.find((x) => x.id === m.machine_class); return c ? { ab: c.ab, bc: c.bc, cd: c.cd } : { ab: 1.4, bc: 2.8, cd: 4.5 }; })());

const heldChip = (/** @type {S | null} */ a) => (a?.held_by_measurement ? el("span", { className: "held-chip" }, icon("gauge", 14), t("held_remeasure_chip")) : null);

/** @param {S | null} a @param {S} m @param {S} acts @param {HTMLElement} gauge */
function hero(a, m, acts, gauge) {
  const v = a ? a.verdict : "UNCHECKED";
  const ul = el("ul", { className: "why-list stack-sm" }, ...buildWhyItems(a, t).map((it) => el("li", { className: "why-row" }, icon(it.iconName, 16), el("span", {}, it.text))));
  if (a?.hint) ul.append(el("li", { className: "why-row muted" }, icon("alert", 16), el("span", {}, a.hint)));
  return el("section", { className: "card stack detail-card" }, gauge,
    el("div", { className: "row" }, a ? renderHealthRing(a.health, v, { size: 64, stroke: 6 }) : el("span", { className: "ring-empty ring-empty-lg", "aria-hidden": "true" }, "—"),
      el("div", { className: "stack-sm" }, el("div", { className: "row" }, el("span", { className: "verdict-pill", dataset: { verdict: v } }, a ? formatVerdictText(v, t) : t("not_checked")), a ? el("span", { className: "chip num" }, t("zone_badge", { zone: a.zone })) : null),
        heldChip(a), el("p", { className: "muted" }, a ? formatTrendSummary(a.trend, t) : t("trend_need_more")))),
    el("div", { className: "row" }, el("a", { href: `#/workorder/${m.id}`, className: "btn btn-accent" }, icon("wrench", 18), t("view_workorder")),
      el("button", { type: "button", onClick: () => acts.onOpenCheck(m.id) }, icon("check", 18), t("nav_check_short"))), renderAiBrief(acts.insight, ul, v));
}

/** @param {S} m @param {S[]} r @param {(id: string, v: number | null, tr: number | null) => void} onSet */
function normBtns(m, r, onSet) {
  const b = el("div", { className: "row" }), l = [...r].reverse().find((x) => x.mode === "meter" && x.vibration_rms !== null);
  if (l) { const ok = isSet(l.bearing_temp_c) && isSet(l.ambient_temp_c); b.append(el("button", { type: "button", className: "btn", onClick: () => onSet(m.id, l.vibration_rms, ok ? Math.round((l.bearing_temp_c - l.ambient_temp_c) * 10) / 10 : null) }, t("normal_reset_btn"))); }
  if (isSet(m.baseline_vibration_rms)) b.append(el("button", { type: "button", className: "btn-ghost", onClick: () => onSet(m.id, null, null) }, t("normal_clear_btn")));
  return b;
}

const kvRow = (/** @type {string} */ k, /** @type {string} */ v) => el("div", { className: "kv-row" }, el("dt", {}, t(k)), el("dd", { className: "num" }, v));

/** @param {S} m @param {S[]} r @param {(id: string, v: number | null, tr: number | null) => void} onSet @param {S | null} a */
const normTab = (m, r, onSet, a) => {
  const b = a?.baseline || {};
  if (!isSet(b.baseline_vibration_rms)) return el("div", { className: "stack-sm" }, el("p", { className: "muted" }, t("normal_none")), normBtns(m, r, onSet));
  return el("div", { className: "stack-sm" }, el("dl", { className: "kv" }, kvRow("normal_vib_k", `${formatNum(b.baseline_vibration_rms, 2)} mm/s`),
    isSet(b.baseline_temp_rise_c) ? kvRow("normal_temp_k", `${formatNum(b.baseline_temp_rise_c, 1)} °C`) : null),
  b.changed_from_baseline ? el("div", { className: "callout", dataset: { verdict: a?.verdict || "WATCH" } }, icon("trendUp", 16), t("normal_changed", { delta: formatNum(b.vibration_delta, 1) })) : null, normBtns(m, r, onSet));
};

/** @param {S} m @param {{ ab: number, bc: number, cd: number }} b */
const oemTab = (m, b) => el("div", { className: "stack-sm" }, el("p", { className: "muted" }, t(m.custom_limits ? "oem_source_custom" : "oem_source_default")), renderZoneLegend(b));

/** @param {S} st @param {string} id @param {S[]} cls @param {S} acts */
export function renderMachineView(st, id, cls, acts) {
  const m = st.machines.find((x) => x.id === id);
  if (!m) return el("div", { className: "card stack-sm" }, el("p", {}, t("machine_not_found")), el("a", { href: "#/fleet", className: "btn" }, t("nav_fleet")));
  const a = st.assessmentsByMachine[m.id] || null, r = st.readingsByMachine[m.id] || [], b = boundsOf(m, cls), flts = a?.faults || [];
  const items = [
    ["readings", "tab_readings", () => renderReadingsTable(r)],
    ["normal", "tab_normal", () => normTab(m, r, acts.onSetBaseline, a)],
    ["oem", "tab_oem", () => oemTab(m, b)],
    ["issues", "tab_issues", () => flts.length ? el("ul", { className: "why-list stack-sm" }, ...flts.map((f) => el("li", { className: "why-row" }, icon("alert", 16), el("span", {}, faultLabel(f.fault_id, t))))) : el("p", { className: "muted" }, t("no_faults"))],
  ].map(([k, lk, panel]) => ({ id: String(k), label: t(String(lk)), panel: /** @type {() => HTMLElement} */ (panel) }));
  return el("section", { className: "stack" }, el("div", { className: "stack-sm" }, renderCrumbs([[t("nav_fleet"), "#/fleet"], [m.name, ""]]), el("div", { className: "page-head" }, el("h1", {}, m.name))),
    el("div", { className: "detail-grid" }, hero(a, m, acts, renderZoneGauge(r, m, a, b)), el("section", { className: "card stack-sm detail-chart-card" }, el("h2", {}, t("detail_chart_title")), renderTrendChart(r, b))),
    renderCostCard(m, a, st.lang), el("section", { className: "card" }, renderTabs(items, acts.activeTab, acts.onTab, m.name)));
}
