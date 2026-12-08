// @ts-check
/** This Week planner: progress at a glance, free time slots, then a To do / In progress / Done board. */
/** @typedef {Record<string, any>} S */
import { boardSummary, buildBoard, planJobs } from "../board.js";
import { inr, planSavings } from "../components/cost-card.js";
import { renderJobBoard } from "../components/job-board.js";
import { renderLoadError } from "../components/load-error.js";
import { renderTickMeter } from "../components/sparks.js";
import { renderTechStepper } from "../components/stepper.js";
import { el } from "../dom.js";
import { formatShortDate } from "../format.js";
import { getActiveLang, t } from "../i18n.js";
import { icon } from "../icons.js";

/** Big "3 of 8 jobs done" with a bar: the one number a supervisor wants first. @param {S} sum */
function progressCard(sum) {
  const bar = el("div", { className: "board-bar", role: "progressbar", "aria-valuemin": "0", "aria-valuemax": "100", "aria-valuenow": String(sum.pct), "aria-label": t("board_progress", { done: sum.done, total: sum.total }) }, el("span", {}));
  /** @type {HTMLElement} */ (bar.firstChild).style.width = `${sum.pct}%`;
  const all = sum.total > 0 && sum.done === sum.total;
  return el("section", { className: "card board-progress", dataset: { all: String(all) } },
    el("div", { className: "row-between" }, el("strong", { className: "board-big num" }, t("board_progress", { done: sum.done, total: sum.total })),
      el("span", { className: "muted num" }, all ? t("board_all_done") : t("board_left", { h: sum.hoursLeft }))),
    bar, el("p", { className: "muted board-help" }, icon("chevron", 14), t("board_help")));
}

/** "This plan avoids about ₹X of breakdown cost": the money reason to do the plan. @param {S[]} jobs @param {S[]} machines @param {string} lang */
function savingsCard(jobs, machines, lang) {
  const s = planSavings(jobs, machines);
  if (!(s.saved > 0)) return null;
  return el("section", { className: "card week-save", "aria-live": "polite" }, el("span", { className: "week-save-ic", "aria-hidden": "true" }, icon("rupee", 22)),
    el("div", { className: "stack-sm" }, el("strong", { className: "week-save-big" }, t("week_saves", { money: inr(s.saved, lang) })),
      el("span", { className: "muted" }, t("week_saves_note", { n: s.counted, total: s.total }))));
}

/** @param {S} w @param {string} lang */
function slotChip(w, lang) {
  const cap = Number(w.capacity_hours || 0), used = Number(w.used_hours || 0), d = new Date(w.start);
  const hh = Number.isNaN(d.getTime()) ? "" : ` · ${d.toISOString().slice(11, 16)}`;
  return el("li", { className: "slot-chip" }, el("strong", {}, `${formatShortDate(w.start, lang)}${hh}`), el("span", { className: "caps num" }, t("week_cap_used", { used, cap })), renderTickMeter(used, cap));
}

/** @param {S} plan @param {string} lang */
function slotStrip(plan, lang) {
  const ws = plan.windows || [];
  const body = ws.length ? el("ul", { className: "slot-list" }, ...ws.map((w) => slotChip(w, lang)))
    : el("p", { className: "muted" }, t("board_no_slots"), " ", el("a", { href: "#/settings" }, t("board_add_slot")));
  return el("section", { className: "board-slots", "aria-labelledby": "slots-h" }, el("h2", { className: "board-h", id: "slots-h" }, t("board_slots")), body);
}

/** @param {S} st @param {S | null} plan @param {{ onTechChange: (n: number) => void, onRetry: () => void, onJobStatus: (key: string, col: string) => void }} acts */
export function renderWeekView(st, plan, acts) {
  const lang = getActiveLang(), head = el("div", { className: "page-head" }, el("h1", {}, t("week_title")), renderTechStepper(st.technicians, acts.onTechChange));
  if (!plan || plan.error) return el("section", { className: "stack" }, head, plan ? renderLoadError(plan, acts.onRetry) : el("div", { className: "skeleton" }));
  const jobs = planJobs(plan), cols = buildBoard(jobs, st.jobs || {});
  return el("section", { className: "stack week-page" }, head, progressCard(boardSummary(cols)), savingsCard(jobs, st.machines, lang), renderJobBoard(cols, lang, acts.onJobStatus), slotStrip(plan, lang));
}
