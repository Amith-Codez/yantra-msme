// @ts-check
/** Breadcrumb trail above page titles (Watermelon app-shell pattern): one tap back to the fleet. */
import { el } from "../dom.js";
import { t } from "../i18n.js";

/** @param {Array<[string, string]>} items [label, href] pairs; the last item is the current page (href ignored). */
export const renderCrumbs = (items) => el("nav", { className: "crumbs no-print", "aria-label": t("crumbs_aria") }, el("ol", {},
  ...items.map(([label, href], i) => el("li", {}, i === items.length - 1 ? el("span", { "aria-current": "page" }, label) : el("a", { href }, label)))));
