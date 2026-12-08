// @ts-check
/** AI explanation of the verdict. The rules engine decides; this only explains it in plain words, fresh for each situation. Falls back to the built-in lines. */
/** @typedef {Record<string, any>} S */
import { el } from "../dom.js";
import { t } from "../i18n.js";
import { icon } from "../icons.js";

/** @param {string} src */
export const aiName = (src) => ({ gemini: "Gemini AI", groq: "Groq AI" })[src] || "AI";

/** @param {string} src @param {string} [key] */
export const aiCredit = (src, key = "ai_written_by") => el("p", { className: "ai-src" }, icon("sparkle", 14), t(key, { who: aiName(src) }));

/** @param {S | undefined} ins @param {HTMLElement} fallback the built-in reason lines @param {string} verdict */
export function renderAiBrief(ins, fallback, verdict) {
  if (!ins || ins.pending) return el("div", { className: "stack-sm" }, fallback, el("p", { className: "ai-loading", "aria-live": "polite" }, icon("sparkle", 14), t("ai_thinking")));
  if (!ins.summary) return fallback;
  return el("div", { className: "ai-brief stack-sm", "aria-live": "polite" },
    el("p", { className: "ai-summary" }, ins.summary),
    el("ul", { className: "why-list stack-sm" }, ...ins.reasons.map((/** @type {string} */ r) => el("li", { className: "why-row" }, icon("chevron", 16), el("span", {}, r)))),
    el("p", { className: "callout", dataset: { verdict } }, icon("wrench", 16), el("span", {}, el("strong", {}, `${t("ai_first")} `), ins.first_action)),
    aiCredit(ins.source));
}
