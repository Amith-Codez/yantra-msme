// @ts-check
/** Control Room Settings view with segmented ARIA tabs. */
/** @typedef {Record<string, any>} S */
import { confirmAction } from "../components/bottom-sheet.js";
import { renderTechStepper } from "../components/stepper.js";
import { renderTabs } from "../components/tabs.js";
import { el, field, targetVal } from "../dom.js";
import { formatShortDate } from "../format.js";
import { getActiveLang, t } from "../i18n.js";
import { icon } from "../icons.js";
import { buildCsvSection, buildMachinesSection } from "./_settings_sections.js";

/** @param {S} w @param {(id: string) => void} onRm */
const slotRow = (w, onRm) => el("li", { className: "slot-row" }, el("span", {}, el("strong", {}, w.label), el("span", { className: "muted num" }, ` · ${formatShortDate(w.start, getActiveLang())} ${String(w.start).slice(11, 16)} · ${w.hours} h`)),
  el("button", { type: "button", className: "btn-ghost btn-icon btn-del", "aria-label": `${t("delete_btn")} ${w.label}`, onClick: () => onRm(w.id) }, icon("trash", 16)));

/** @param {S} st @param {S} acts */
function schedTab(st, acts) {
  let lbl = t("win_default_label"), start = "", hrs = 4;
  const list = st.windows.length ? el("ul", { className: "slot-rows" }, ...st.windows.map((w) => slotRow(w, acts.onRemoveWindow))) : el("p", { className: "callout", dataset: { tone: "info" } }, icon("week", 16), t("sched_default_note"));
  return el("div", { className: "stack" }, el("div", { className: "row-between" }, renderTechStepper(st.technicians, acts.onTechChange)),
    el("section", { className: "stack-sm" }, el("h2", { className: "board-h" }, t("sched_slots")), list),
    el("div", { className: "card card-compact stack" }, el("div", { className: "grid-2" }, field("win-lbl", t("win_label"), "text", lbl, (v) => { lbl = v; }),
      field("win-start", t("win_start"), "datetime-local", "", (v) => { start = v; }), field("win-hrs", t("win_hours"), "number", "4", (v) => { hrs = Number(v || 2); })),
    el("button", { type: "button", className: "btn-accent", onClick: () => { if (start) acts.onAddWindow({ id: `w-${Date.now()}`, label: lbl, start: new Date(start).toISOString(), hours: hrs }); } }, icon("plus", 16), t("add_window"))));
}

/** @param {S} st @param {S} acts */
const prefsTab = (st, acts) => el("div", { className: "card grid-2" },
  el("div", {}, el("label", { for: "set-lang" }, t("settings_lang")), el("select", { id: "set-lang", onChange: (/** @type {Event} */ e) => acts.onLang(targetVal(e)) },
    ...[["en", "English"], ["hi", "हिंदी"], ["mr", "मराठी"]].map(([v, l]) => el("option", { value: v, selected: st.lang === v }, l)))),
  el("div", {}, el("label", {}, t("settings_theme")), el("button", { type: "button", onClick: () => acts.onTheme(st.theme === "dark" ? "light" : "dark") },
    icon(st.theme === "dark" ? "sun" : "moon", 16), t(st.theme === "dark" ? "theme_light" : "theme_dark"))),
  el("div", {}, el("label", {}, t("tour_label")), el("button", { type: "button", onClick: acts.onTour }, icon("sparkle", 16), t("tour_restart"))));

/** @param {S} st @param {() => void} onReset */
function dataCard(st, onReset) {
  const exp = () => { const u = URL.createObjectURL(new Blob([JSON.stringify(st, null, 2)], { type: "application/json" })); el("a", { href: u, download: "yantra-backup.json" }).click(); URL.revokeObjectURL(u); };
  const rst = async () => { if (await confirmAction(t("confirm_reset_title"), t("confirm_reset_body"), t("reset_app"))) onReset(); };
  return el("div", { className: "card row-between" }, el("button", { type: "button", onClick: exp }, t("export_json")), el("button", { type: "button", className: "btn-danger", onClick: rst }, icon("trash", 16), t("reset_app")));
}

/** @param {S} st @param {S[]} cls @param {S} acts */
export function renderSettingsView(st, cls, acts) {
  const items = [
    ["machines", "set_tab_machines", () => buildMachinesSection(st, cls, acts)],
    ["schedule", "set_tab_schedule", () => schedTab(st, acts)],
    ["data", "set_tab_data", () => el("div", { className: "stack" }, buildCsvSection(st, acts.onImportRows), dataCard(st, acts.onReset))],
    ["prefs", "set_tab_prefs", () => prefsTab(st, acts)],
  ].map(([id, k, panel]) => ({ id: String(id), label: t(String(k)), panel: /** @type {() => HTMLElement} */ (panel) }));
  return el("section", { className: "stack" }, el("div", { className: "page-head" }, el("h1", {}, t("settings_title"))),
    el("section", { className: "card" }, renderTabs(items, acts.activeTab, acts.onTab, t("settings_title"))));
}
