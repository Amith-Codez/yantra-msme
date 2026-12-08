// @ts-check
/** Native <dialog> bottom-sheet & confirmation dialog controllers. */
import { el } from "../dom.js";
import { t } from "../i18n.js";
import { icon } from "../icons.js";

const dlg = (/** @type {string} */ id) => /** @type {HTMLDialogElement | null} */ (document.getElementById(id));

/** @param {HTMLDialogElement} d */
export function installLightDismissFallback(d) {
  if ("closedBy" in HTMLDialogElement.prototype) return;
  let down = false;
  const out = (/** @type {PointerEvent} */ e) => { const r = d.getBoundingClientRect(); return e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom; };
  d.addEventListener("pointerdown", (e) => { down = out(e); });
  d.addEventListener("pointerup", (e) => { if (down && out(e)) d.close(""); });
}

/** @param {string} title @param {HTMLElement} body */
export function openSheet(title, body) {
  const d = dlg("check-dialog");
  if (!d) return null;
  if (!d.dataset.boundClose) { d.dataset.boundClose = "1"; installLightDismissFallback(d); d.addEventListener("close", () => { d.returnValue = ""; }); }
  const head = el("div", { className: "row-between" }, el("h1", { id: "check-dialog-title" }, title),
    el("button", { type: "button", className: "btn-ghost btn-icon", "aria-label": t("close_btn"), onClick: () => d.close("") }, icon("close", 18)));
  d.replaceChildren(el("div", { className: "stack" }, head, body));
  if (!d.open) d.showModal();
  return d;
}

export function closeSheet() { const d = dlg("check-dialog"); if (d?.open) d.close(""); }

/** @param {string} title @param {string} body @param {string} okLbl @returns {Promise<boolean>} */
export function confirmAction(title, body, okLbl) {
  const d = dlg("confirm-dialog");
  if (!d) return Promise.resolve(false);
  return new Promise((res) => {
    const end = (/** @type {boolean} */ ok) => { if (d.open) d.close(""); d.returnValue = ""; res(ok); };
    d.replaceChildren(el("div", { className: "stack" }, el("h1", { id: "confirm-dialog-title" }, title), el("p", {}, body),
      el("div", { className: "row-between" }, el("button", { type: "button", autofocus: true, onClick: () => end(false) }, t("cancel_btn")),
        el("button", { type: "button", className: "btn-danger", onClick: () => end(true) }, okLbl))));
    d.oncancel = () => res(false); d.showModal();
  });
}
