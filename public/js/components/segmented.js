// @ts-check
/** Accessible 3-way segmented control. */
import { el } from "../dom.js";

/** @param {Array<{ id: string, label: string }>} opts @param {string} active @param {(id: string) => void} onChg */
export function renderSegmented(opts, active, onChg) {
  const idx = Math.max(0, opts.findIndex((o) => o.id === active));
  const box = el("div", { className: "segmented", role: "tablist", dataset: { activeIndex: String(idx) } }, el("div", { className: "segmented-thumb", "aria-hidden": "true" }));
  opts.forEach((o, i) => box.append(el("button", { type: "button", role: "tab", className: "segmented-btn", "aria-selected": o.id === active ? "true" : "false",
    onClick: () => { box.dataset.activeIndex = String(i); onChg(o.id); } }, o.label)));
  return box;
}
