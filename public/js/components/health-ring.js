// @ts-check
/** Animated SVG circular health ring with red zero-health track. */
import { el, svgEl } from "../dom.js";

/** @param {number} score @param {string} verdict @param {{ size?: number, stroke?: number }} [opts] @returns {HTMLElement} */
export function renderHealthRing(score, verdict, opts = {}) {
  const s = opts.size || 52, sw = opts.stroke || 5, r = (s - sw) / 2, c = 2 * Math.PI * r, pct = Math.max(0, Math.min(100, score)), off = c * (1 - pct / 100);
  const ring = { cx: s / 2, cy: s / 2, r, "stroke-width": sw };
  const bg = svgEl("circle", { ...ring, class: "ring-bg", "data-zero": pct ? "0" : "1" });
  const fg = svgEl("circle", { ...ring, class: "ring-fg", "data-verdict": verdict, "stroke-dasharray": c.toFixed(1), "stroke-dashoffset": off.toFixed(1) });
  const val = el("span", { className: "ring-val num" }, `${pct}`);
  const wrap = el("div", { className: "ring-wrap", dataset: { size: String(s) } },
    svgEl("svg", { viewBox: `0 0 ${s} ${s}`, width: s, height: s, className: "ring-svg", "aria-hidden": "true" }, bg, fg), val);
  if (typeof window !== "undefined" && !window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) {
    const t0 = performance.now(), step = (/** @type {number} */ now) => {
      const k = Math.min(1, (now - t0) / 240), e = 1 - Math.pow(1 - k, 3);
      fg.setAttribute("stroke-dashoffset", (c - (c - off) * e).toFixed(1)); val.textContent = String(Math.round(pct * e));
      if (k < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  }
  return wrap;
}
