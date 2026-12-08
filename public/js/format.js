// @ts-check
/** Pure formatting helpers for verdicts, trends, dates, numbers, and WhatsApp text. */
/** @type {Record<string, string>} */
const ICONS = { HEALTHY: "✅", WATCH: "👀", FIX_THIS_WEEK: "🔧", STOP_NOW: "⛔" };
/** @param {string} v */
export const verdictIcon = (v) => ICONS[v] || "ℹ️";
/** @param {string} v @param {(k: string, vars?: Record<string, string | number>) => string} tr */
export const formatVerdict = (v, tr) => `${verdictIcon(v)} ${tr(`verdict_${v}`)}`;
/** @param {string} v @param {(k: string, vars?: Record<string, string | number>) => string} tr */
export const formatVerdictText = (v, tr) => tr(`verdict_${v}`);

/** @param {{ status?: string, days_to_next_zone?: number | null, next_zone?: string | null } | null | undefined} t0 @param {(k: string, vars?: Record<string, string | number>) => string} tr */
export const formatTrendSummary = (t0, tr) => (!t0 || t0.status === "insufficient_data" ? tr("trend_need_more")
  : t0.status === "stable" ? tr("trend_stable") : t0.status === "beyond_horizon" ? tr("trend_beyond")
    : t0.days_to_next_zone !== null && t0.days_to_next_zone !== undefined ? tr("days_to_next", { days: t0.days_to_next_zone, zone: t0.next_zone || "" }) : tr("trend_worsening_d"));

/** @param {string} iso @param {string} [lang] */
export function formatShortDate(iso, lang = "en") {
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? iso : d.toLocaleDateString(lang === "hi" ? "hi-IN" : lang === "mr" ? "mr-IN" : "en-IN", { day: "numeric", month: "short" });
}

/** @param {number | null | undefined} v @param {number} [d] */
export const formatNum = (v, d = 1) => (v === null || v === undefined || Number.isNaN(v) ? "—" : Number(v).toFixed(d));

/** @param {{ machine_name: string, steps: Array<{id: string, kind: string, text: string}>, est_hours: number, parts: string[] }} wo @param {(k: string, vars?: Record<string, string | number>) => string} tr */
export function formatWorkOrderText(wo, tr) {
  const lines = [`*Yantra ${tr("wo_title")}: ${wo.machine_name}*`, ""];
  for (const s of wo.steps) lines.push(`${s.id}. ${s.text}`);
  lines.push("", tr("wo_hours", { hours: wo.est_hours }));
  if (wo.parts.length) lines.push(`${tr("wo_parts")}: ${wo.parts.join(", ")}`);
  return lines.join("\n");
}
