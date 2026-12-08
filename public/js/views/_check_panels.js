// @ts-check
/** Quick Check, Meter & Speak sub-panels. */
/** @typedef {Record<string, any>} S */
import { el, targetVal } from "../dom.js";
import { t } from "../i18n.js";
import { icon } from "../icons.js";
import { checkPlausibility } from "../plausibility.js";
import { isSpeechInSupported, startListening } from "../voice.js";

/** @param {string} n @param {string} leg @param {Array<[string, string]>} opts @param {string} cur @param {(v: string) => void} onS */
const rg = (n, leg, opts, cur, onS) => el("fieldset", {}, el("legend", {}, leg), el("div", { className: "qc-grid" }, ...opts.map(([v, l]) =>
  el("div", { className: "qc-option", dataset: { sev: String(Math.min(2, opts.findIndex((o) => o[0] === v) * (opts.length === 2 ? 2 : 1))) } }, el("input", { type: "radio", id: `qc-${n}-${v}`, name: n, value: v, checked: cur === v, onChange: () => onS(v) }), el("label", { for: `qc-${n}-${v}` }, el("span", {}, l))))));

/** @param {S} d */
export const buildQuickPanel = (d) => el("div", { className: "stack-sm" },
  ...[["sound", "qc_sound_q", ["normal", "unusual", "grinding"], "sound"], ["heat", "qc_heat_q", ["cool", "warm", "too_hot"], "heat"], ["shaking", "qc_shake_q", ["normal", "more", "severe"], "shake"]].map(([k, q, os, p]) =>
    rg(k, t(q), os.map((o) => [o, t(`qc_${p}_${o}`)]), d.qc[k], (v) => { d.qc[k] = v; })),
  rg("leak", t("qc_leak_q"), [["no", t("no")], ["yes", t("yes")]], d.qc.leak_or_smell ? "yes" : "no", (v) => { d.qc.leak_or_smell = v === "yes"; }));

/** @param {S} d */
export function buildMeterPanel(d) {
  const hints = el("div", { className: "stack-sm", "aria-live": "polite" });
  const ref = () => hints.replaceChildren(...checkPlausibility(d.meter, t).map((h) => el("div", { className: "warn-box" }, h)));
  const sp = [["vibration_rms", "vib", 0, 50, "0.1"], ["bearing_temp_c", "bearing", -10, 150, "0.5"],
    ["ambient_temp_c", "ambient", -10, 60, "0.5"], ["current_a", "current", 0, 2000, "0.1"], ["hours_since_service", "hours", 0, 1e5, "1"]];
  ref();
  return el("div", { className: "stack-sm" }, hints, ...sp.map(([k, l, lo, hi, s]) =>
    el("div", {}, el("label", { for: `mtr-${k}` }, t(`meter_${l}`)), el("input", { id: `mtr-${k}`, type: "number", step: s, min: String(lo), max: String(hi), value: d.meter[k] ?? "",
      onInput: (/** @type {Event} */ e) => { const v = targetVal(e); d.meter[k] = v === "" ? null : Number(v); ref(); } }))));
}

/** @param {S} d @param {string} lang @param {(txt: string) => Promise<void>} onP */
export function buildSpeakPanel(d, lang, onP) {
  /** @type {{ stop: () => void } | null} */
  let rec = null;
  const ta = /** @type {HTMLTextAreaElement} */ (el("textarea", { id: "speak-text", rows: "3", maxlength: "300", value: d.speakText || "", onInput: (/** @type {Event} */ e) => { d.speakText = targetVal(e); } }));
  const lbl = el("span", {}, t("speak_start")), rst = () => { rec = null; lbl.textContent = t("speak_start"); };
  const btn = el("button", { type: "button", className: "btn-accent", hidden: !isSpeechInSupported(), onClick: () => {
    if (rec) { rec.stop(); return; }
    lbl.textContent = t("speak_stop"); rec = startListening(lang, { onResult: (x) => { ta.value = x; d.speakText = x; }, onError: rst, onEnd: rst });
  } }, icon("mic", 18), lbl);
  return el("div", { className: "stack-sm" }, el("p", { className: "muted" }, t("speak_hint")), btn, el("label", { for: "speak-text" }, t("speak_transcript")), ta,
    el("button", { type: "button", onClick: () => onP(ta.value) }, t("speak_parse_btn")));
}
