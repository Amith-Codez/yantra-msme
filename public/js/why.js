// @ts-check
/** Pure localized "Why?" items from structured assessment fields. */
/** @typedef {Record<string, any>} S */
/** @typedef {(k: string, v?: Record<string, string | number>) => string} Tr */
const Z = ["A", "B", "C", "D"];
/** @type {Record<string, string>} */
const DIR = { temp_above_baseline: "ev_temp_above_baseline", current_ratio: "ev_current_ratio", underload: "ev_underload", service_overdue: "ev_service_overdue", breakdown: "ev_breakdown", noise: "ev_noise", "quick.leak_or_smell": "ev_quick_leak_or_smell" };
/** @type {Record<string, [string, string, string]>} */
const PAIR = { temp_level: ["critical", "ev_temp_level_critical", "ev_temp_level_hot"], current_level: ["overload", "ev_current_level_overload", "ev_current_level_high"], "quick.sound": ["grinding", "ev_quick_sound_grinding", "ev_quick_sound_unusual"], "quick.heat": ["too_hot", "ev_quick_heat_too_hot", "ev_quick_heat_warm"] };

/** "today" / "yesterday" / "3 days ago" in the active language. @param {number} d @param {Tr} tr */
export const relDays = (d, tr) => (d <= 0 ? tr("when_today") : d === 1 ? tr("when_yesterday") : tr("when_days_ago", { days: d }));

/** @param {string} id @param {Tr} tr */
export const faultLabel = (id, tr) => { const k = `fault_${id}`, s = tr(k); return s === k ? id.replaceAll("_", " ") : s; };

/** @param {{ field: string, value: any }} ev @param {Tr} tr */
export const formatEvidence = (ev, tr) => (ev.field === "zone_rank" ? tr("ev_zone_rank", { zone: Z[Number(ev.value)] || "D" })
  : PAIR[ev.field] ? tr(ev.value === PAIR[ev.field][0] ? PAIR[ev.field][1] : PAIR[ev.field][2])
    : DIR[ev.field] ? tr(DIR[ev.field]) : ev.field.replaceAll(".", " ").replaceAll("_", " "));

/** @param {S | null | undefined} t0 @param {Tr} tr */
const trendTxt = (t0, tr) => (!t0 || t0.status === "insufficient_data" ? tr("why_trend_insufficient")
  : t0.status === "stable" ? tr("why_trend_stable") : t0.status === "beyond_horizon" ? tr("why_trend_beyond")
    : t0.days_to_next_zone !== null && t0.days_to_next_zone !== undefined ? tr("why_trend_worsening", { days: t0.days_to_next_zone, zone: t0.next_zone || "" }) : tr("why_trend_worsening_d"));

/** @param {Array<{ field: string }>} evs */
function pickIc(evs) {
  const f = new Set(evs.map((e) => e.field));
  if (f.has("temp_level") || f.has("temp_above_baseline") || f.has("quick.heat")) return "thermometer";
  if (f.has("zone_rank")) return "vibration";
  return f.has("breakdown") || f.has("current_level") || f.has("underload") ? "alert" : "wrench";
}

/** @param {S} b @param {Tr} tr @param {Array<{ iconName: string, text: string }>} out */
function pushBase(b, tr, out) {
  if (!b) return;
  if (b.changed_from_baseline) out.push({ iconName: "vibration", text: tr("why_baseline_vib", { delta: Math.round(Number(b.vibration_delta || 0) * 10) / 10 }) });
  if (b.temp_above_baseline) out.push({ iconName: "thermometer", text: tr("why_baseline_temp") });
}

/** @param {S[] | undefined} faults @param {Tr} tr @param {Array<{ iconName: string, text: string }>} out */
function pushFaults(faults, tr, out) {
  for (const f of faults || []) {
    const evs = f.evidence || [], flt = faultLabel(f.fault_id, tr), rsn = evs.map((e) => formatEvidence(e, tr)).join(tr("why_and"));
    out.push({ iconName: pickIc(evs), text: rsn ? tr("why_fault_line", { fault: flt, reasons: rsn }) : flt });
  }
}

/** @param {S | null | undefined} a @param {Tr} tr @returns {Array<{ iconName: string, text: string }>} */
export function buildWhyItems(a, tr) {
  if (!a) return [];
  const h = a.held_by_measurement, tl = trendTxt(a.trend, tr);
  /** @type {Array<{ iconName: string, text: string }>} */
  const out = [{ iconName: "vibration", text: tr(`why_zone_${a.zone || "A"}`) }];
  if (h) out.push({ iconName: "gauge", text: tr("why_held_meter", { vib: h.vibration_rms, zone: h.zone, when: relDays(h.days_ago, tr) }) });
  if (a.confidence === "low") out.push({ iconName: "alert", text: tr("why_low_conf") });
  if (tl) out.push({ iconName: "trendUp", text: tl });
  pushBase(a.baseline, tr, out); pushFaults(a.faults, tr, out);
  return out;
}
