// @ts-check
/** First-visit guided tour: a shimmering invite (Take the tour / Skip), then short coach cards that open each key screen and spotlight what matters. */
/** @typedef {{ go: (hash: string) => void, machineId: () => string, needsSample: () => boolean, loadSample: () => Promise<void> }} TourCtx */
/** @typedef {{ title: string, body: string, hash: (id: string) => string, spot: string, needsId?: boolean }} Step */
import { el } from "../dom.js";
import { t } from "../i18n.js";
import { icon } from "../icons.js";

export const TOUR_KEY = "yantra:tour";
/** @type {Step[]} */
export const TOUR_STEPS = [
  { title: "tour_1_t", body: "tour_1_b", hash: () => "#/fleet", spot: ".bento-row" },
  { title: "tour_2_t", body: "tour_2_b", hash: (id) => `#/machine/${id}`, spot: ".detail-card", needsId: true },
  { title: "tour_3_t", body: "tour_3_b", hash: (id) => `#/workorder/${id}`, spot: ".step-item", needsId: true },
  { title: "tour_4_t", body: "tour_4_b", hash: () => "#/fleet", spot: "#mobile-header select, .sidebar-foot .btn" },
];

/** Steps that can run: machine steps need a checked machine. @param {boolean} hasMachine */
export const tourSteps = (hasMachine) => TOUR_STEPS.filter((s) => hasMachine || !s.needsId);

const seen = () => { try { return localStorage.getItem(TOUR_KEY) === "done"; } catch { return true; } };
const markSeen = () => { try { localStorage.setItem(TOUR_KEY, "done"); } catch { /* private mode: tour may show again */ } };
const calm = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;
/** @param {string} sel */
const visible = (sel) => /** @type {HTMLElement | undefined} */ ([...document.querySelectorAll(sel)].find((n) => n instanceof HTMLElement && n.offsetParent !== null));

/** @type {MutationObserver | null} */
let obs = null;
/** @type {HTMLElement | null} */
let card = null;
let spotSel = "", needScroll = false;

const clearSpot = () => document.querySelectorAll(".tour-spot").forEach((n) => n.classList.remove("tour-spot"));
/** Keep the spotlight on the target even after the page re-renders (e.g. when the AI text arrives). @param {boolean} scroll */
function applySpot(scroll) {
  const n = visible(spotSel);
  if (!n || n.classList.contains("tour-spot")) return;
  clearSpot(); n.classList.add("tour-spot");
  if (scroll || needScroll) n.scrollIntoView({ block: "start", behavior: calm() ? "auto" : "smooth" });
  needScroll = false;
}
/** Wait up to ~12 s for the screen (and any AI text) to load its target. @param {number} tries */
const waitSpot = (tries = 75) => { if (visible(spotSel)) applySpot(true); else if (tries > 0) setTimeout(() => waitSpot(tries - 1), 160); };

export function endTour() { obs?.disconnect(); obs = null; clearSpot(); card?.remove(); card = null; spotSel = ""; markSeen(); }

/** @param {number} i @param {number} n */
const dots = (i, n) => el("span", { className: "tour-dots", "aria-hidden": "true" }, ...Array.from({ length: n }, (_, k) => el("span", { dataset: { on: String(k <= i) } })));

/** @param {Step[]} steps @param {number} i @param {TourCtx} ctx */
function showStep(steps, i, ctx) {
  const s = steps[i], last = i === steps.length - 1;
  spotSel = s.spot; needScroll = true; clearSpot(); ctx.go(s.hash(ctx.machineId())); card?.remove();
  const next = el("button", { type: "button", className: "btn btn-accent", onClick: () => (last ? endTour() : showStep(steps, i + 1, ctx)) },
    t(last ? "tour_done" : "tour_next"), last ? null : icon("chevron", 16));
  card = el("div", { className: "tour-card", role: "dialog", "aria-modal": "false", "aria-labelledby": "tour-t", "aria-describedby": "tour-b",
    onKeydown: (/** @type {KeyboardEvent} */ e) => { if (e.key === "Escape") endTour(); } },
  el("div", { className: "row-between" }, el("span", { className: "caps tour-count" }, t("tour_step", { n: i + 1, total: steps.length })), dots(i, steps.length)),
  el("h2", { id: "tour-t" }, icon("sparkle", 18), t(s.title)), el("p", { id: "tour-b" }, t(s.body)),
  el("div", { className: "tour-actions" }, el("button", { type: "button", className: "btn btn-ghost", onClick: endTour }, t("tour_skip_all")), next));
  document.body.append(card); next.focus({ preventScroll: true }); waitSpot();
}

/** @param {TourCtx} ctx */
export async function startTour(ctx) {
  endTour();
  if (ctx.needsSample()) await ctx.loadSample();
  const main = document.getElementById("main-content");
  obs = new window.MutationObserver(() => applySpot(false));
  if (main) obs.observe(main, { childList: true });
  showStep(tourSteps(Boolean(ctx.machineId())), 0, ctx);
}

/** The invite pop-up: fades in with a light sweep; Esc or Skip closes it for good. @param {TourCtx} ctx */
export function openTourInvite(ctx) {
  const d = /** @type {HTMLDialogElement} */ (el("dialog", { className: "tour-invite", "aria-labelledby": "tour-inv-t", "aria-describedby": "tour-inv-b" }));
  const close = (/** @type {boolean} */ go) => { if (d.open) d.close(); d.remove(); if (go) startTour(ctx); else markSeen(); };
  d.append(el("div", { className: "tour-glow", "aria-hidden": "true" }, icon("sparkle", 28)),
    el("h2", { id: "tour-inv-t" }, t("tour_invite_title")), el("p", { id: "tour-inv-b", className: "muted" }, t("tour_invite_body")),
    el("div", { className: "tour-actions" }, el("button", { type: "button", className: "btn btn-ghost", onClick: () => close(false) }, t("tour_skip")),
      el("button", { type: "button", className: "btn btn-accent", onClick: () => close(true) }, t("tour_go"), icon("chevron", 16))));
  d.addEventListener("cancel", (e) => { e.preventDefault(); close(false); });
  document.body.append(d); d.showModal();
}

/** Show the invite once per device, a moment after the app appears. @param {TourCtx} ctx */
export function offerTourOnce(ctx) { if (!seen()) setTimeout(() => openTourInvite(ctx), calm() ? 0 : 700); }
