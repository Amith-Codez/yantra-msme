// @ts-check
/** "Fix now vs. wait for a breakdown" money comparison. Pure estimate from the owner's own hourly loss and the repair hours the rules engine picked. */
/** @typedef {Record<string, any>} S */
import { el } from "../dom.js";
import { t } from "../i18n.js";
import { icon } from "../icons.js";

/** Assumptions, shown to the user under the card. A breakdown repair is unplanned: it takes longer (no prepared parts, tools or people, more parts damaged) and parts must be fetched. */
export const COST_ASSUMPTIONS = { breakdownRepairFactor: 3, partsWaitHours: 16 };

/** @param {number} hourly money lost per hour stopped @param {number} repairHours planned job length @returns {null | { planned: number, breakdown: number, saved: number, plannedHours: number, breakdownHours: number }} */
export function costOfWaiting(hourly, repairHours) {
  if (!(hourly > 0) || !(repairHours > 0)) return null;
  const breakdownHours = repairHours * COST_ASSUMPTIONS.breakdownRepairFactor + COST_ASSUMPTIONS.partsWaitHours;
  const planned = Math.round(repairHours * hourly), breakdown = Math.round(breakdownHours * hourly);
  return { planned, breakdown, saved: breakdown - planned, plannedHours: repairHours, breakdownHours };
}

/** @param {S} m */
const hourlyLoss = (m) => Number(m.criticality?.downtime_cost_per_hour || 0);

/** Breakdown cost this week's plan avoids. Hours are summed per machine first, so the parts wait counts once per machine.
 * @param {S[]} jobs planner jobs ({ task: { machine_id, est_hours } }) @param {S[]} machines @returns {{ saved: number, counted: number, total: number }} */
export function planSavings(jobs, machines) {
  /** @type {Record<string, number>} */
  const hrs = {};
  for (const j of jobs) hrs[j.task.machine_id] = (hrs[j.task.machine_id] || 0) + Number(j.task.est_hours || 0);
  const wins = machines.map((m) => costOfWaiting(hourlyLoss(m), hrs[m.id] || 0)).filter((c) => c !== null);
  return { saved: wins.reduce((a, c) => a + (c?.saved || 0), 0), counted: wins.length, total: Object.keys(hrs).length };
}

/** @param {number} n @param {string} lang */
export const inr = (n, lang) => new Intl.NumberFormat(lang === "en" ? "en-IN" : `${lang}-IN`, { style: "currency", currency: "INR", maximumFractionDigits: 0 }).format(n);

/** @param {string} cls @param {string} k @param {number} money @param {number} hrs @param {number} pct @param {string} lang */
function side(cls, k, money, hrs, pct, lang) {
  const fill = el("span", {}); fill.style.width = `${Math.max(4, pct)}%`;
  return el("div", { className: `cost-side ${cls}` }, el("span", { className: "caps" }, t(k)), el("strong", { className: "num cost-big" }, inr(money, lang)),
    el("span", { className: "muted num" }, t("cost_hours_stopped", { h: Math.round(hrs * 10) / 10 })), el("div", { className: "cost-bar", "aria-hidden": "true" }, fill));
}

/** @param {S} m @param {S | null} a @param {string} lang @returns {HTMLElement | null} */
export function renderCostCard(m, a, lang) {
  if (!a || a.verdict === "HEALTHY" || !(a.repair_hours > 0)) return null;
  const c = costOfWaiting(Number(m.criticality?.downtime_cost_per_hour || 0), a.repair_hours), head = el("h2", {}, icon("rupee", 18), t("cost_title"));
  if (!c) return el("section", { className: "card stack-sm cost-card" }, head, el("p", { className: "muted" }, t("cost_need_rate")), el("a", { href: "#/settings", className: "btn" }, t("cost_set_rate")));
  return el("section", { className: "card stack cost-card", dataset: { verdict: a.verdict } }, head,
    el("div", { className: "cost-grid" }, side("cost-now", "cost_fix_now", c.planned, c.plannedHours, (c.planned / c.breakdown) * 100, lang), side("cost-later", "cost_breakdown", c.breakdown, c.breakdownHours, 100, lang)),
    el("p", { className: "callout", dataset: { verdict: "HEALTHY" } }, t("cost_saves", { money: inr(c.saved, lang) })),
    el("p", { className: "muted cost-note" }, t("cost_note", { f: COST_ASSUMPTIONS.breakdownRepairFactor, w: COST_ASSUMPTIONS.partsWaitHours })));
}
