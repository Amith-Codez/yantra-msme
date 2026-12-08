// @ts-check
/** Control Room responsive shell: desktop left sidebar + mobile bars. */
/** @typedef {Record<string, any>} S */
import { el, targetVal } from "../dom.js";
import { icon } from "../icons.js";
import { t } from "../i18n.js";

let sigCache = "";
const lnk = (/** @type {string} */ h, /** @type {string} */ ic, /** @type {string} */ l, /** @type {boolean} */ cur, /** @type {boolean} */ dot, /** @type {string} */ cls) =>
  el("a", { href: h, className: cls, "aria-current": cur ? "page" : false }, icon(ic), el("span", {}, l), dot ? el("span", { className: "nav-badge-dot", title: t("fleet_alerts_dot") }) : null);
const brand = () => el("a", { href: "#/fleet", className: "brand" }, el("img", { src: "/icons/icon.svg", alt: "", className: "brand-mark", width: 28, height: 28 }), el("span", {}, t("app_name")));

/** @param {S} st @param {string} seg @param {boolean} stop @param {S} acts */
function sidebar(st, seg, stop, acts) {
  const f = seg === "fleet" || seg === "machine", dk = st.theme === "dark", ls = ["en", "hi", "mr"];
  return [brand(),
    el("button", { type: "button", className: "btn btn-accent btn-check-main", onClick: () => acts.onOpenCheck() }, icon("check", 18), t("nav_check_short")),
    el("span", { className: "side-label", "aria-hidden": "true" }, t("side_menu")),
    el("nav", { className: "nav-list", "aria-label": "Main" }, lnk("#/fleet", "fleet", t("nav_fleet"), f, stop, "nav-item"),
      lnk("#/week", "week", t("nav_week"), seg === "week", false, "nav-item"), lnk("#/settings", "settings", t("nav_settings"), seg === "settings", false, "nav-item")),
    el("div", { className: "sidebar-foot" }, el("span", { className: "side-label", "aria-hidden": "true" }, t("side_prefs")),
      el("button", { type: "button", className: "btn btn-ghost", onClick: () => acts.onLang(ls[(ls.indexOf(st.lang) + 1) % 3]) }, icon("globe", 18), { en: "English", hi: "हिंदी", mr: "मराठी" }[st.lang] || "English"),
      el("button", { type: "button", className: "btn btn-ghost", onClick: () => acts.onTheme(dk ? "light" : "dark") }, icon(dk ? "sun" : "moon", 18), t(dk ? "theme_light" : "theme_dark")),
      el("button", { type: "button", className: "btn btn-ghost", onClick: acts.onTour }, icon("sparkle", 18), t("tour_restart")))];
}

/** @param {S} st @param {string} seg @param {boolean} stop @param {S} acts */
function mobile(st, seg, stop, acts) {
  const f = seg === "fleet" || seg === "machine";
  return {
    top: [brand(), el("select", { "aria-label": t("settings_lang"), onChange: (/** @type {Event} */ e) => acts.onLang(targetVal(e)) },
      el("option", { value: "en", selected: st.lang === "en" }, "EN"), el("option", { value: "hi", selected: st.lang === "hi" }, "हिंदी"), el("option", { value: "mr", selected: st.lang === "mr" }, "मराठी"))],
    bot: [lnk("#/fleet", "fleet", t("nav_fleet"), f, stop, "mob-tab"), lnk("#/week", "week", t("nav_week"), seg === "week", false, "mob-tab"),
      el("div", { className: "mob-check-wrap" }, el("button", { type: "button", className: "mob-check-btn", "aria-label": t("nav_check_full"), onClick: () => acts.onOpenCheck() }, icon("plus", 24))),
      lnk("#/settings", "settings", t("nav_settings"), seg === "settings", false, "mob-tab")],
  };
}

/** @param {S} st @param {string} seg @param {S} acts */
export function renderShell(st, seg, acts) {
  const stop = st.machines.some((/** @type {S} */ m) => st.assessmentsByMachine[m.id]?.verdict === "STOP_NOW");
  const sig = `${st.onboarded}|${seg}|${st.lang}|${st.theme}|${stop}`;
  if (sig === sigCache) return;
  sigCache = sig;
  const side = document.getElementById("app-sidebar"), mHead = document.getElementById("mobile-header"), mNav = document.getElementById("mobile-nav"), skip = document.getElementById("skip-link");
  if (skip) skip.textContent = t("skip_to_content");
  const show = true;
  if (side) { side.hidden = !show; if (show) side.replaceChildren(...sidebar(st, seg, stop, acts)); }
  if (mHead && mNav) { mHead.hidden = !show; mNav.hidden = !show; if (show) { const { top, bot } = mobile(st, seg, stop, acts); mHead.replaceChildren(...top); mNav.replaceChildren(...bot); } }
}
