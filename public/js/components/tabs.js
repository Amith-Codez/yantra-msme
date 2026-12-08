// @ts-check
/** Accessible ARIA tablist + single visible tabpanel with keyboard arrow support. */
import { el } from "../dom.js";
import { getTabTargetIndex } from "../router.js";

/** @param {Array<{ id: string, label: string, panel: () => HTMLElement }>} items @param {string} activeId @param {(id: string) => void} onSel @param {string} label */
export function renderTabs(items, activeId, onSel, label) {
  const cur = items.find((x) => x.id === activeId) || items[0], list = el("div", { className: "tablist", role: "tablist", "aria-label": label });
  /** @type {HTMLElement[]} */
  const bs = items.map((it, i) => {
    const a = it.id === cur.id;
    return el("button", { type: "button", id: `tab-${it.id}`, role: "tab", className: "tab-btn", "aria-selected": a ? "true" : "false", tabindex: a ? "0" : "-1",
      onClick: () => onSel(it.id),
      onKeydown: (/** @type {KeyboardEvent} */ ev) => { const n = getTabTargetIndex(i, items.length, ev.key); if (n !== null) { ev.preventDefault(); onSel(items[n].id); requestAnimationFrame(() => bs[n]?.focus()); } } }, it.label);
  });
  list.append(...bs);
  return el("div", { className: "stack-sm" }, list, el("div", { role: "tabpanel", "aria-labelledby": `tab-${cur.id}`, tabindex: "0", className: "tabpanel-inner" }, cur.panel()));
}
