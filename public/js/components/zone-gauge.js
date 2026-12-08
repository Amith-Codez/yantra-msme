// @ts-check
/** ISO 10816 zone needle gauge with three sub-metric cells (after the 60fps "readiness meter" pattern). */
/** @typedef {Record<string, any>} S */
import { el, svgEl } from "../dom.js";
import { formatNum } from "../format.js";
import { t } from "../i18n.js";

const ZONES = [["A", "healthy"], ["B", "watch"], ["C", "fix"], ["D", "stop"]];
const [CX, CY, R] = [120, 118, 96];

/** Needle position 0..1: each ISO zone takes a quarter of the dial; zone D ends at 1.6 × the C/D limit (pure).
 * @param {number} v @param {{ ab: number, bc: number, cd: number }} b */
export function zoneFraction(v, b) {
  const edges = [0, b.ab, b.bc, b.cd, b.cd * 1.6], x = Math.max(0, Math.min(v, edges[4]));
  for (let i = 0; i < 4; i += 1) if (x <= edges[i + 1]) return (i + (x - edges[i]) / (edges[i + 1] - edges[i] || 1)) / 4;
  return 1;
}

/** @param {number} f fraction 0..1 @param {number} r */
const pt = (f, r) => { const a = Math.PI * (1 - f); return [CX + r * Math.cos(a), CY - r * Math.sin(a)]; };
/** @param {number} f0 @param {number} f1 */
const arc = (f0, f1) => { const [x0, y0] = pt(f0, R), [x1, y1] = pt(f1, R); return `M${x0.toFixed(1)},${y0.toFixed(1)} A${R},${R} 0 0 1 ${x1.toFixed(1)},${y1.toFixed(1)}`; };

/** @param {number | null} v @param {{ ab: number, bc: number, cd: number }} b */
function dial(v, b) {
  const svg = svgEl("svg", { viewBox: "0 0 240 132", class: "zg-svg", "aria-hidden": "true" });
  ZONES.forEach(([z, c], i) => { svg.append(svgEl("path", { d: arc(i / 4 + 0.006, (i + 1) / 4 - 0.006), class: `zg-arc zg-${c}` }));
    const [lx, ly] = pt((i + 0.5) / 4, R - 26), tx = svgEl("text", { x: lx.toFixed(1), y: (ly + 4).toFixed(1), class: "zg-zone" }); tx.textContent = z; svg.append(tx); });
  for (let k = 0; k <= 20; k += 1) { const [x0, y0] = pt(k / 20, R + 9), [x1, y1] = pt(k / 20, R + (k % 5 ? 13 : 16)); svg.append(svgEl("line", { x1: x0, y1: y0, x2: x1, y2: y1, class: "zg-tick" })); }
  if (v !== null) { const [nx, ny] = pt(zoneFraction(v, b), R - 8); svg.append(svgEl("line", { x1: CX, y1: CY, x2: nx.toFixed(1), y2: ny.toFixed(1), class: "zg-needle" })); }
  svg.append(svgEl("circle", { cx: CX, cy: CY, r: 7, class: "zg-hub" }));
  return svg;
}

/** @param {string} k @param {string} val @param {string} [tone] */
const cell = (k, val, tone = "") => el("div", { className: "zg-cell", dataset: { tone } }, el("span", { className: "caps" }, t(k)), el("strong", { className: "num" }, val));

const lastMeter = (/** @type {S[]} */ rs) => [...rs].reverse().find((r) => r.mode === "meter" && typeof r.vibration_rms === "number") || null;
const loadPct = (/** @type {S} */ r, /** @type {S} */ m) => (r.current_a && m.rated_current_a ? Math.round((r.current_a / m.rated_current_a) * 100) : null);

/** Numbers shown on the gauge, from the latest meter reading (pure). @param {S[]} readings @param {S} m @param {S | null} a */
export function gaugeMetrics(readings, m, a) {
  const last = lastMeter(readings), days = a?.trend?.days_to_next_zone ?? null;
  return last ? { vib: last.vibration_rms, temp: last.bearing_temp_c ?? null, load: loadPct(last, m), days } : { vib: null, temp: null, load: null, days };
}

const tone = (/** @type {number | null} */ v, /** @type {(x: number) => boolean} */ bad) => (v !== null && bad(v) ? "bad" : "");
const fmt = (/** @type {number | null} */ v, /** @type {string} */ unit, /** @type {number} */ d = 0) => (v === null ? "—" : `${formatNum(v, d)}${unit}`);

/** @param {S[]} readings @param {S} m @param {S | null} a @param {{ ab: number, bc: number, cd: number }} b */
export function renderZoneGauge(readings, m, a, b) {
  const g = gaugeMetrics(readings, m, a), none = g.vib === null;
  const label = none ? t("zg_no_meter") : t("zg_aria", { vib: formatNum(g.vib, 1), zone: a?.zone || "" });
  return el("div", { className: "zg", role: "img", "aria-label": label },
    el("div", { className: "zg-dial" }, dial(g.vib, b), el("div", { className: "zg-read" }, el("strong", { className: "num" }, fmt(g.vib, "", 1)), el("span", { className: "muted" }, none ? t("zg_no_meter") : "mm/s RMS"))),
    el("div", { className: "zg-cells" }, cell("zg_temp", fmt(g.temp, " °C")), cell("zg_load", fmt(g.load, "%"), tone(g.load, (x) => x > 110)),
      cell("zg_days", fmt(g.days, ""), tone(g.days, (x) => x <= 7))));
}
