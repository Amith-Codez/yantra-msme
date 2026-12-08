// @ts-check
/** Printable job-card Work Order view. */
/** @typedef {Record<string, any>} S */
import { aiCredit } from "../components/ai-brief.js";
import { renderCrumbs } from "../components/crumbs.js";
import { renderLoadError } from "../components/load-error.js";
import { renderSegmented } from "../components/segmented.js";
import { showToast } from "../components/toast.js";
import { el } from "../dom.js";
import { formatVerdictText, formatWorkOrderText } from "../format.js";
import { t } from "../i18n.js";
import { icon } from "../icons.js";
import { groupWorkOrderSteps } from "../router.js";
import { isSpeechOutSupported, readAloud } from "../voice.js";

/** @type {Map<string, Set<string>>} */
const doneMap = new Map();
/** @param {string} id @param {number} tot @param {HTMLElement} w */
const setProg = (id, tot, w) => {
  const n = doneMap.get(id)?.size || 0;
  w.replaceChildren(el("p", { className: "wo-safety" }, icon("shield", 16), t("wo_safety_notice")),
    el("div", { className: "wo-prog" }, el("progress", { className: "cap-bar", value: String(n), max: String(Math.max(tot, 1)), "aria-label": t("wo_progress", { done: n, total: tot }) }), el("span", { className: "num" }, t("wo_progress", { done: n, total: tot }))));
};
const grpEl = (/** @type {S} */ g, /** @type {Set<string>} */ done, /** @type {() => void} */ onTgl) => el("section", { className: "stack-sm" },
  el("div", { className: "wo-group-head" }, icon(g.iconName, 18), el("h2", {}, t(g.labelKey))),
  ...g.steps.map((s) => {
    const k = (/** @type {boolean} */ b) => (b ? "true" : "false"), lbl = el("label", { className: "step-check", dataset: { stepId: s.id, kind: s.kind, done: k(done.has(s.id)) } },
      el("input", { type: "checkbox", checked: done.has(s.id), "aria-label": s.text, onChange: () => { if (done.has(s.id)) done.delete(s.id); else done.add(s.id); lbl.dataset.done = k(done.has(s.id)); onTgl(); } }), el("span", {}, s.text));
    const how = s.how?.length ? el("details", { className: "step-how" }, el("summary", {}, icon("sparkle", 14), t("wo_how")), el("ol", {}, ...s.how.map((/** @type {string} */ h) => el("li", {}, h)))) : null;
    return el("div", { className: "step-item" }, lbl, how);
  }));
const bar = (/** @type {string} */ txt, /** @type {string} */ l, /** @type {(x: string) => void} */ onL) => {
  const b = (/** @type {string} */ ic, /** @type {string} */ lbl, /** @type {() => void} */ fn, /** @type {boolean} */ hd = false) => el("button", { type: "button", hidden: hd, onClick: fn }, icon(ic, 16), t(lbl));
  return el("div", { className: "wo-actionbar no-print" }, el("div", { className: "row" },
    b("volume", "wo_read_aloud", () => readAloud(txt.replaceAll("*", ""), l), !isSpeechOutSupported()),
    el("a", { href: `https://wa.me/?text=${encodeURIComponent(txt)}`, target: "_blank", rel: "noopener noreferrer", className: "btn btn-accent" }, icon("share", 16), t("wo_whatsapp")),
    b("print", "wo_print", () => window.print()), b("copy", "wo_copy", async () => { if (navigator.clipboard) await navigator.clipboard.writeText(txt); showToast(t("wo_copied")); })),
  renderSegmented([{ id: "en", label: "EN" }, { id: "hi", label: "हिंदी" }, { id: "mr", label: "मराठी" }], l, onL));
};

/** @param {S | null} wo @param {string | null} verdict @param {string} lang @param {(l: string) => void} onLang @param {() => void} onRetry */
export function renderWorkOrderView(wo, verdict, lang, onLang, onRetry) {
  if (!wo || wo.error) return el("section", { className: "stack" }, el("h1", {}, t("wo_title")), wo ? renderLoadError(wo, onRetry) : el("div", { className: "skeleton" }));
  if (!doneMap.has(wo.machine_id)) doneMap.set(wo.machine_id, new Set());
  const done = /** @type {Set<string>} */ (doneMap.get(wo.machine_id)), tot = wo.steps.length, prog = el("div", { className: "stack-sm" });
  setProg(wo.machine_id, tot, prog);
  const v = verdict || "FIX_THIS_WEEK", gEl = groupWorkOrderSteps(wo.steps).map((g) => grpEl(g, done, () => setProg(wo.machine_id, tot, prog)));
  const kv = (/** @type {string} */ k, /** @type {Node | string} */ val) => el("div", { className: "kv-row" }, el("dt", {}, t(k)), el("dd", {}, val));
  const head = el("section", { className: "card stack wo-head" }, el("div", { className: "stack-sm" }, el("span", { className: "caps" }, t("wo_title")), el("h1", {}, wo.machine_name)),
    el("dl", { className: "kv" }, kv("wo_status", el("span", { className: "verdict-pill", dataset: { verdict: v } }, formatVerdictText(v, t))),
      kv("wo_time", el("span", { className: "num" }, `${wo.est_hours} h`)), kv("wo_parts", wo.parts.length ? wo.parts.join(", ") : "—")), prog,
    wo.source === "template" ? el("p", { className: "ai-src" }, t("wo_src_template")) : aiCredit(wo.source, "wo_written_by"));
  const crumbs = renderCrumbs([[t("nav_fleet"), "#/fleet"], [wo.machine_name, `#/machine/${wo.machine_id}`], [t("wo_title"), ""]]);
  return el("section", { className: "stack" }, crumbs, head, el("div", { className: "card stack" }, ...gEl), bar(formatWorkOrderText(wo, t), lang, onLang));
}
