// @ts-check
/** Check sheet controller. */
/** @typedef {Record<string, any>} S */
import { postParseVoice } from "../api.js";
import { closeSheet, openSheet } from "../components/bottom-sheet.js";
import { renderSegmented } from "../components/segmented.js";
import { showToast } from "../components/toast.js";
import { el, targetVal } from "../dom.js";
import { t } from "../i18n.js";
import { icon } from "../icons.js";
import { buildMeterPanel, buildQuickPanel, buildSpeakPanel } from "./_check_panels.js";

const okV = (/** @type {unknown} */ v) => v !== null && v !== undefined;
/** @param {S} d @param {S} res */
const applyQ = (d, res) => {
  let h = okV(res.leak_or_smell); if (h) d.qc.leak_or_smell = Boolean(res.leak_or_smell);
  for (const k of ["sound", "heat", "shaking"]) if (res[k]) { d.qc[k] = res[k]; h = true; }
  if (h && d.mode === "speak") d.mode = "quick";
};
/** @param {S} d @param {S} res @param {S[]} ms */
const applyV = (d, res, ms) => {
  const m = res.machine_name && ms.find((x) => x.name.toLowerCase() === res.machine_name.toLowerCase());
  if (m) d.machineId = m.id;
  for (const k of ["vibration_rms", "bearing_temp_c", "current_a"]) if (okV(res[k])) { d.meter[k] = res[k]; d.mode = "meter"; }
  applyQ(d, res); if (res.breakdown) d.breakdown = true;
};

/** @param {S} d @param {boolean} brk */
const payload = (d, brk) => {
  const ts = new Date().toISOString();
  if (brk || d.breakdown) return { timestamp: ts, mode: "breakdown", breakdown: true, note: d.note };
  return d.mode === "meter" ? { timestamp: ts, mode: "meter", ...d.meter, breakdown: false, note: d.note }
    : { timestamp: ts, mode: "quick_check", quick_check: { ...d.qc }, breakdown: false, note: d.note };
};

/** @param {S} st @param {S} d @param {S} ctx */
function bodyOf(st, d, ctx) {
  const sel = el("select", { id: "chk-machine", onChange: (/** @type {Event} */ e) => { d.machineId = targetVal(e); } }, ...st.machines.map((m) => el("option", { value: m.id, selected: m.id === d.machineId }, m.name)));
  const seg = renderSegmented(["quick", "meter", "speak"].map((id) => ({ id, label: t(`mode_${id}`) })), d.mode, (id) => { d.mode = id; ctx.rm(); });
  const note = el("input", { id: "chk-note", type: "text", maxlength: "300", value: d.note, onInput: (/** @type {Event} */ e) => { d.note = targetVal(e); } });
  const btns = el("div", { className: "grid-2" }, el("button", { type: "button", className: "btn-danger btn-lg", onClick: () => ctx.sub(true) }, icon("alert", 18), t("breakdown_btn")),
    el("button", { type: "button", className: "btn-accent btn-lg", onClick: () => ctx.sub(false) }, icon("check", 18), t("save_btn")));
  return [el("div", {}, el("label", { for: "chk-machine" }, t("select_machine")), sel), seg, ctx.notice, ctx.slot, el("div", {}, el("label", { for: "chk-note" }, t("note_label")), note), btns];
}

/** @param {S} st @param {string | undefined} initId @param {(mId: string, r: S) => Promise<void>} onSave */
export function openCheckSheet(st, initId, onSave) {
  if (!st.machines.length) return;
  const d = { machineId: initId || st.machines[0].id, mode: "quick", speakText: "", note: "", breakdown: false, qc: { sound: "normal", heat: "cool", shaking: "normal", leak_or_smell: false },
    meter: { vibration_rms: null, bearing_temp_c: null, ambient_temp_c: 32, current_a: null, hours_since_service: null } };
  const body = el("div", { className: "stack" }), notice = el("div", { className: "hint-box", hidden: true }, t("speak_confirm_hint")), slot = el("div", {});
  const onVoice = async (/** @type {string} */ txt) => {
    if (!txt.trim()) return;
    try { applyV(d, await postParseVoice(txt, st.lang, st.machines.map((m) => m.name)), st.machines); notice.hidden = false; redraw(); }
    catch { showToast(t("err_network")); }
  };
  const rm = () => slot.replaceChildren(d.mode === "meter" ? buildMeterPanel(d) : d.mode === "speak" ? buildSpeakPanel(d, st.lang, onVoice) : buildQuickPanel(d));
  const sub = async (/** @type {boolean} */ brk) => { await onSave(d.machineId, payload(d, brk)); closeSheet(); };
  const redraw = () => { rm(); body.replaceChildren(...bodyOf(st, d, { notice, slot, rm, sub })); };
  redraw(); openSheet(t("check_title"), body);
}
