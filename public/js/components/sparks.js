// @ts-check
/** Small data marks: sparkline + delta, segmented verdict bar and tick meter (Watermelon card patterns). */
/** @typedef {Record<string, any>} S */
import { el, svgEl } from "../dom.js";

export const VERDICTS = ["STOP_NOW", "FIX_THIS_WEEK", "WATCH", "HEALTHY"];

/** Last `n` meter vibration values of a machine, oldest first. @param {S[]} readings @param {number} [n] @returns {number[]} */
export const meterSeries = (readings, n = 8) =>
  readings.filter((r) => r.mode === "meter" && typeof r.vibration_rms === "number").slice(-n).map((r) => r.vibration_rms);

/** Polyline points scaled into a w×h box (pure). @param {number[]} vals @param {number} w @param {number} h @returns {string} */
export function sparkPoints(vals, w, h) {
  if (vals.length < 2) return "";
  const lo = Math.min(...vals), hi = Math.max(...vals), span = hi - lo || 1, step = w / (vals.length - 1);
  return vals.map((v, i) => `${(i * step).toFixed(1)},${(h - 2 - ((v - lo) / span) * (h - 4)).toFixed(1)}`).join(" ");
}

/** Change from previous to latest value, rounded to 0.1. @param {number[]} vals @returns {number | null} */
export const lastDelta = (vals) => (vals.length < 2 ? null : Math.round((vals[vals.length - 1] - vals[vals.length - 2]) * 10) / 10);

/** Filled tick count for a used/capacity meter (pure). @param {number} used @param {number} cap @param {number} [n] */
export const ticksFilled = (used, cap, n = 10) => (cap <= 0 ? 0 : Math.min(n, Math.max(0, Math.round((used / cap) * n))));

/** @param {number[]} vals @param {string} verdict @param {string} label */
export function renderSpark(vals, verdict, label) {
  const d = lastDelta(vals);
  if (d === null) return null;
  const sign = d > 0 ? "+" : d < 0 ? "−" : "±";
  return el("div", { className: "spark-row" },
    svgEl("svg", { viewBox: "0 0 84 26", width: 84, height: 26, class: "spark", "data-verdict": verdict, "aria-hidden": "true" }, svgEl("polyline", { points: sparkPoints(vals, 84, 26) })),
    el("span", { className: "spark-delta num", dataset: { dir: d > 0 ? "up" : d < 0 ? "down" : "flat" }, title: label }, `${sign}${Math.abs(d).toFixed(1)} mm/s`));
}

/** @param {Record<string, number>} counts @param {string} label */
export const renderVerdictBar = (counts, label) => el("div", { className: "vbar", role: "img", "aria-label": label },
  ...VERDICTS.filter((v) => counts[v]).map((v) => {
    const seg = el("span", { className: "vbar-seg", dataset: { verdict: v } }); // counts are in the filter tiles; the bar shows proportion only
    seg.style.flexGrow = String(counts[v]); // CSSOM, allowed under style-src 'self'
    return seg;
  }));

/** @param {number} used @param {number} cap */
export const renderTickMeter = (used, cap) => {
  const k = ticksFilled(used, cap), over = used > cap;
  return el("div", { className: "tick-meter", dataset: { over: over ? "1" : "0" }, "aria-hidden": "true" }, ...Array.from({ length: 10 }, (_, i) => el("span", { className: i < k ? "tick on" : "tick" })));
};
