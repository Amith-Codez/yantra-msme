// @ts-check
/** Live-region toast banner. */
import { announce, el } from "../dom.js";

/** @param {string} msg @param {number} [ms] */
export function showToast(msg, ms = 3500) {
  const r = document.getElementById("toast-region"); announce(msg); if (!r) return;
  const n = el("div", { className: "toast" }, msg); r.append(n); setTimeout(() => n.remove(), ms);
}
