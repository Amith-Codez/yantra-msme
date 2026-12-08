// @ts-check
/** Compact machine card: top dot+name+ring, 2-line reason, verdict pill + single action. */
/** @typedef {Record<string, any>} S */
import { el } from "../dom.js";
import { formatTrendSummary, formatVerdictText } from "../format.js";
import { t } from "../i18n.js";
import { icon } from "../icons.js";
import { faultLabel } from "../why.js";
import { renderHealthRing } from "./health-ring.js";
import { meterSeries, renderSpark } from "./sparks.js";

/** @param {S | null} a @returns {string} */
export const pickCardReason = (a) => (!a ? t("card_first_check")
  : a.held_by_measurement ? t("held_card_reason")
    : a.baseline?.changed_from_baseline ? t("normal_changed", { delta: Math.round((a.baseline.vibration_delta || 0) * 10) / 10 })
      : formatTrendSummary(a.trend, t));

/** Most important likely fault of an assessment, or null (Tractian-style "fault first" line). @param {S | null} a @returns {string | null} */
export const topFaultId = (a) => (a?.faults?.length ? a.faults[0].fault_id : null);
const faultLine = (/** @type {S | null} */ a) => { const f = topFaultId(a); return f ? el("span", { className: "mc-fault" }, faultLabel(f, t)) : null; };

const stop = (/** @type {Event} */ e) => e.stopPropagation();
/** A never-checked machine has no score yet: show an empty dashed ring, never a fake 100. @param {S | null} a @param {string} v */
const cardRing = (a, v) => (typeof a?.health === "number" ? renderHealthRing(a.health, v, { size: 40, stroke: 4 }) : el("span", { className: "ring-empty", "aria-hidden": "true" }, "—"));

/** @param {S} m @param {S | null} a @param {string} v @param {(id: string) => void} onCheck */
function cardAction(m, a, v, onCheck) {
  if (v === "STOP_NOW" || v === "FIX_THIS_WEEK") return el("a", { href: `#/workorder/${m.id}`, className: "btn mc-act", onClick: stop }, t("view_workorder"));
  return el("button", { type: "button", className: a ? "btn mc-act" : "btn btn-accent mc-act", onClick: (/** @type {Event} */ e) => { stop(e); onCheck(m.id); } }, t("nav_check"));
}

/** @param {S} m @param {S | null} a @param {{ readings?: S[], onCheck: (id: string) => void, onOpen: (id: string) => void }} acts */
export function renderVerdictCard(m, a, acts) {
  const v = a?.verdict || "UNCHECKED";
  const head = el("div", { className: "mc-head" },
    el("div", { className: "mc-name-wrap" }, el("span", { className: "status-dot", dataset: { verdict: v } }), el("div", { className: "mc-names" },
      el("a", { href: `#/machine/${m.id}`, className: "mc-title", onClick: stop }, m.name), faultLine(a))),
    el("div", { className: "mc-right" }, cardRing(a, v), el("span", { className: "mc-chev muted", "aria-hidden": "true" }, icon("chevron", 16))));
  return el("article", { className: "machine-card stagger-card", dataset: { verdict: v }, onClick: () => acts.onOpen(m.id) },
    head, renderSpark(meterSeries(acts.readings || []), v, t("spark_delta_title")), el("div", { className: "mc-reason clamp-2" }, pickCardReason(a)),
    el("div", { className: "mc-foot" }, el("span", { className: "verdict-pill mc-pill-desk", dataset: { verdict: v } }, a ? formatVerdictText(v, t) : t("not_checked")), cardAction(m, a, v, acts.onCheck)));
}
