// @ts-check
/** Technicians − n + stepper, shared by This Week and Settings so both look and behave the same. */
import { el } from "../dom.js";
import { t } from "../i18n.js";

/** @param {number} value @param {(n: number) => void} onChange */
export function renderTechStepper(value, onChange) {
  const n = Number(value || 1), b = (/** @type {string} */ k, /** @type {boolean} */ dis, /** @type {number} */ d, /** @type {string} */ txt) =>
    el("button", { type: "button", "aria-label": t(k), disabled: dis, onClick: () => onChange(Math.min(20, Math.max(1, n + d))) }, txt);
  return el("div", { className: "row" }, el("span", { className: "caps" }, t("week_techs")),
    el("div", { className: "stepper" }, b("tech_dec", n <= 1, -1, "−"), el("span", { className: "num", "aria-live": "polite" }, `${n}`), b("tech_inc", n >= 20, 1, "+")));
}
