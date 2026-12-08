// @ts-check
/** In-app "Get started" panel shown on the fleet screen until machines exist: language, sample factory, add own machines, 3 steps. */
/** @typedef {Record<string, any>} S */
import { renderZoneGauge } from "../components/zone-gauge.js";
import { el } from "../dom.js";
import { t } from "../i18n.js";
import { icon } from "../icons.js";

/** The real ISO zone gauge with a labelled example reading, so the first screen shows the product, not a decoration. */
const EXAMPLE = { readings: [{ mode: "meter", vibration_rms: 3.1, bearing_temp_c: 58, current_a: 11 }], machine: { rated_current_a: 12 }, assessment: { zone: "C", trend: { days_to_next_zone: 9 } } };
const exampleGauge = () => el("figure", { className: "card stack-sm welcome-illo" },
  renderZoneGauge(EXAMPLE.readings, EXAMPLE.machine, EXAMPLE.assessment, { ab: 1.4, bc: 2.8, cd: 4.5 }), el("figcaption", { className: "muted" }, t("welcome_example")));

/** @param {S} st @param {{ onLang: (l: string) => void, onLoadSample: () => void, onAddOwn: () => void }} acts */
export function renderWelcomeView(st, acts) {
  const langs = [["en", "English"], ["hi", "हिंदी"], ["mr", "मराठी"]].map(([id, lbl]) =>
    el("button", { type: "button", className: st.lang === id ? "btn-accent" : "btn-ghost", "aria-pressed": st.lang === id ? "true" : "false", onClick: () => acts.onLang(id) }, lbl));
  const steps = [["1", "check"], ["2", "gauge"], ["3", "week"]].map(([n, ic]) =>
    el("div", { className: "card card-compact stack-sm" }, el("div", { className: "row" }, el("span", { className: "caps num" }, `0${n}`), icon(ic, 16)),
      el("strong", {}, t(`welcome_step_${n}`)), el("p", { className: "muted" }, t(`welcome_step_${n}_desc`))));
  const left = el("div", { className: "stack welcome-hero" },
    el("h1", {}, t("welcome_head_pre"), el("span", { className: "hero-hl" }, t("welcome_head_hl"))), el("p", { className: "muted" }, t("welcome_sub")),
    el("div", { className: "chip-row" }, ...["welcome_chip_1", "welcome_chip_2", "welcome_chip_3"].map((k) => el("span", { className: "chip" }, t(k)))),
    el("div", { className: "stack-sm" }, el("span", { className: "caps" }, t("welcome_lang")), el("div", { className: "row" }, ...langs)),
    el("div", { className: "row" }, el("button", { type: "button", className: "btn-accent btn-lg", onClick: acts.onLoadSample }, icon("play", 18), t("welcome_sample")),
      el("button", { type: "button", className: "btn btn-lg", onClick: acts.onAddOwn }, icon("plus", 18), t("welcome_add"))));
  return el("section", { className: "welcome-shell stack" }, el("div", { className: "welcome-grid" }, left, exampleGauge()), el("div", { className: "step-strip" }, ...steps));
}
