// @ts-check
/** Safe DOM creation helpers (textContent only). */
/** @param {HTMLElement} n @param {string} k @param {unknown} v */
function applyAttr(n, k, v) {
  if (!v && v !== 0) return;
  if (k.startsWith("on") && typeof v === "function") n.addEventListener(k.slice(2).toLowerCase(), /** @type {EventListener} */ (v));
  else if (k === "className") n.className = String(v);
  else if (k === "dataset") Object.assign(n.dataset, v);
  else n.setAttribute(k, v === true ? "" : String(v));
}

/** @param {string} tag @param {Record<string, unknown>} [attrs] @param {...(Node | string | null | undefined)} ch @returns {HTMLElement} */
export function el(tag, attrs = {}, ...ch) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) applyAttr(n, k, v);
  for (const c of ch) if (c !== null && c !== undefined) n.append(typeof c === "string" ? document.createTextNode(c) : c);
  return n;
}

/** @param {string} tag @param {Record<string, string | number>} [attrs] @param {...SVGElement} ch @returns {SVGElement} */
export function svgEl(tag, attrs = {}, ...ch) {
  const n = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, String(v));
  for (const c of ch) n.append(c);
  return n;
}

/** @param {Event} ev @returns {string} */
export const targetVal = (ev) => /** @type {HTMLInputElement} */ (ev.target).value;

/** @param {string} id @param {string} lbl @param {string} type @param {string} val @param {(v: string) => void} onSet */
export const field = (id, lbl, type, val, onSet) =>
  el("div", {}, el("label", { for: id }, lbl), el("input", { id, type, value: val, onInput: (/** @type {Event} */ e) => onSet(targetVal(e)) }));

/** @param {string} msg */
export function announce(msg) {
  const r = document.getElementById("live-announcer"); if (!r) return;
  r.textContent = ""; requestAnimationFrame(() => { r.textContent = msg; });
}
