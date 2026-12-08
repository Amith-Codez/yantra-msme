// @ts-check
/** Error card with a retry button, shown instead of an endless skeleton when a request fails. */
import { el } from "../dom.js";
import { t } from "../i18n.js";
import { icon } from "../icons.js";

/** Map a failed request to a small error marker the views understand (pure). @param {unknown} e @returns {{ error: "rate" | "load" }} */
export const toLoadError = (e) => ({ error: /** @type {{ status?: number } | null} */ (e)?.status === 429 ? "rate" : "load" });

/** @param {{ error: string }} err @param {() => void} onRetry */
export const renderLoadError = (err, onRetry) => el("div", { className: "card stack-sm load-error", role: "alert" },
  el("div", { className: "row" }, icon("alert", 18), el("strong", {}, t(err.error === "rate" ? "load_rate_limited" : "load_failed"))),
  el("div", { className: "row" }, el("button", { type: "button", className: "btn btn-accent", onClick: onRetry }, icon("undo", 16), t("load_retry"))));
