// @ts-check
/** Form field with an "i" button that opens a plain-language note: what the value means and where to find it on the shop floor. */
import { el } from "../dom.js";
import { t } from "../i18n.js";

/** @param {string} id @param {string} labelKey @param {string} helpKey @param {HTMLElement} control */
export function helpField(id, labelKey, helpKey, control) {
  const helpId = `${id}-help`, help = el("p", { id: helpId, className: "field-help", hidden: true }, t(helpKey));
  const btn = el("button", { type: "button", className: "info-btn", "aria-expanded": "false", "aria-controls": helpId, "aria-label": t("help_about", { field: t(labelKey) }),
    onClick: () => { const open = help.hidden; help.hidden = !open; btn.setAttribute("aria-expanded", String(open)); } }, "i");
  control.setAttribute("aria-describedby", helpId);
  return el("div", { className: "help-field" }, el("div", { className: "lbl-row" }, el("label", { for: id }, t(labelKey)), btn), help, control);
}

/** @param {string} id @param {string} type @param {string} value @param {string} placeholder @param {(v: string) => void} onSet */
export const textInput = (id, type, value, placeholder, onSet) => el("input", { id, type, value, placeholder, inputmode: type === "number" ? "decimal" : null,
  onInput: (/** @type {Event} */ e) => onSet(/** @type {HTMLInputElement} */ (e.target).value) });
