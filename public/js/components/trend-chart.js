// @ts-check
/** Control Room SVG vibration trend chart & readings table. */
/** @typedef {Record<string, any>} S */
import { el, svgEl } from "../dom.js";
import { formatNum, formatShortDate } from "../format.js";
import { getActiveLang, t } from "../i18n.js";

const [W, H, PL, PR, PT, PB] = [560, 340, 46, 42, 16, 24];

/** @param {SVGElement} svg @param {{ ab: number, bc: number, cd: number }} b @param {number} maxY @param {(v: number) => number} toY */
function drawBands(svg, b, maxY, toY) {
  const pw = W - PL - PR;
  /** @type {Array<[string, string, number, number]>} */
  const bands = [["band-d", "D", maxY, b.cd], ["band-c", "C", b.cd, b.bc], ["band-b", "B", b.bc, b.ab], ["band-a", "A", b.ab, 0]];
  for (const [cls, z, top, bot] of bands) {
    const [y1, y2] = [toY(Math.min(maxY, top)), toY(Math.max(0, bot))];
    if (y2 > y1) { svg.append(svgEl("rect", { x: PL, y: y1, width: pw, height: y2 - y1, class: cls })); const t0 = svgEl("text", { x: 4, y: (y1 + y2) / 2 + 4, class: "chart-zone" }); t0.textContent = z; svg.append(t0); }
  }
  for (const val of [b.ab, b.bc, b.cd]) {
    const y = toY(val); svg.append(svgEl("line", { x1: PL, x2: W - PR, y1: y, y2: y, class: "chart-axis" }));
    const l = svgEl("text", { x: 18, y: y + 4, class: "chart-label" }); l.textContent = String(val); svg.append(l);
  }
}

/** @param {SVGElement} svg @param {S[]} m @param {(v: number) => number} toY */
function drawSeries(svg, m, toY) {
  if (!m.length) return;
  const pw = W - PL - PR, step = m.length > 1 ? pw / (m.length - 1) : 0;
  const pts = m.map((r, i) => ({ x: m.length > 1 ? PL + i * step : PL + pw / 2, y: toY(Number(r.vibration_rms)), val: Number(r.vibration_rms) }));
  svg.append(svgEl("path", { d: pts.map((p, i) => `${i ? "L" : "M"}${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(" "), class: "trend-line" }));
  pts.forEach((p, i) => {
    const last = i === pts.length - 1, d = svgEl("circle", { cx: p.x.toFixed(1), cy: p.y.toFixed(1), r: last ? 4.5 : 4, tabindex: "0", class: last ? "trend-dot trend-dot-last" : "trend-dot" });
    const tip = svgEl("title", {}); tip.textContent = `${formatNum(p.val, 2)} mm/s`; d.append(tip); svg.append(d);
  });
  const end = pts[pts.length - 1], lbl = svgEl("text", { x: Math.min(W - PR + 4, end.x + 7), y: Math.max(PT + 8, end.y + 4), class: "chart-latest" });
  lbl.textContent = formatNum(end.val, 1); svg.append(lbl);
}

/** @param {S[]} readings @param {{ ab: number, bc: number, cd: number }} bounds */
export function renderTrendChart(readings, bounds) {
  const m = readings.filter((r) => r.mode === "meter" && r.vibration_rms !== null && r.vibration_rms !== undefined);
  const maxY = Math.max(bounds.cd * 1.25, ...m.map((r) => Number(r.vibration_rms || 0)), 1), ph = H - PT - PB;
  const toY = (/** @type {number} */ v) => PT + ph - (Math.min(maxY, Math.max(0, v)) / maxY) * ph;
  const ttl = svgEl("title", {}); ttl.textContent = t("detail_chart_title");
  const svg = svgEl("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", class: "trend-svg" }, ttl);
  drawBands(svg, bounds, maxY, toY); drawSeries(svg, m, toY);
  return el("figure", { className: "stack-sm trend-fig" }, el("div", { className: "chart-wrap" }, svg), el("figcaption", {}, renderZoneLegend(bounds)));
}

/** The four ISO zones as plain words with their limits, in the same colours as the gauge. @param {{ ab: number, bc: number, cd: number }} b */
export function renderZoneLegend(b) {
  const rows = [["A", `< ${b.ab}`], ["B", `${b.ab}–${b.bc}`], ["C", `${b.bc}–${b.cd}`], ["D", `≥ ${b.cd}`]];
  return el("ul", { className: "zone-legend", "aria-label": t("zone_legend_aria") }, ...rows.map(([z, r]) => el("li", { dataset: { zone: z } },
    el("span", { className: "zl-sw", "aria-hidden": "true" }), el("strong", {}, `${z} · ${t(`zone_mean_${z}`)}`), el("span", { className: "num muted" }, `${r} mm/s`))));
}

/** @param {S[]} readings */
export function renderReadingsTable(readings) {
  const lang = getActiveLang();
  const thead = el("thead", {}, el("tr", {}, ...["col_date", "col_mode", "col_vib", "col_temp", "col_current", "col_hours"].map((c) => el("th", { scope: "col" }, t(c)))));
  const tbody = el("tbody", {}, ...[...readings].reverse().map((r) => {
    const tmp = r.bearing_temp_c !== null && r.bearing_temp_c !== undefined ? `${formatNum(r.bearing_temp_c, 0)} / ${formatNum(r.ambient_temp_c, 0)} °C` : "—";
    return el("tr", {}, el("td", {}, formatShortDate(r.timestamp, lang)), el("td", {}, t(r.mode === "meter" ? "mode_meter" : "mode_quick")),
      el("td", {}, formatNum(r.vibration_rms, 2)), el("td", {}, tmp), el("td", {}, formatNum(r.current_a, 1)), el("td", {}, formatNum(r.hours_since_service, 0)));
  }));
  return el("div", { className: "chart-wrap list-defer" }, el("table", { className: "data-table" }, el("caption", { className: "visually-hidden" }, t("detail_history_title")), thead, tbody));
}
