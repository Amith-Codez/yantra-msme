// @ts-check
/** Planner board: To do / In progress / Done. A job moves with one tap on its button (works with keyboard, touch, screen readers) or by dragging the card to another column (mouse). */
/** @typedef {Record<string, any>} S */
import { BOARD_COLS, nextCol } from "../board.js";
import { el } from "../dom.js";
import { formatShortDate, formatVerdictText } from "../format.js";
import { t } from "../i18n.js";
import { icon } from "../icons.js";

/** @type {Record<string, string>} */
const COL_ICON = { todo: "circle", doing: "progress", done: "check" };
/** @type {Record<string, [string, string]>} */
const ACT = { todo: ["job_start", "play"], doing: ["job_done", "check"], done: ["job_reopen", "undo"] };
let dragKey = "", showCol = "todo";
/** @param {string} key @returns {HTMLElement | undefined} */
const cardByKey = (key) => [...document.querySelectorAll(".job-card")].find((c) => c instanceof HTMLElement && c.dataset.key === key) || undefined;

/** @param {S} tk @param {string} lang */
export const jobTitle = (tk, lang) => tk.title?.[lang] || tk.title?.en || tk.task_id;

/** @param {S} w @param {string} lang */
function whenText(w, lang) {
  if (w.kind === "now") return t("when_now");
  if (w.kind === "unplaced") return t(w.reason === "after_deadline" ? "reason_after_deadline" : "reason_no_capacity", { extra: w.extra });
  const d = new Date(w.start);
  return Number.isNaN(d.getTime()) ? t("week_needs_slot") : `${formatShortDate(w.start, lang)} · ${d.toISOString().slice(11, 16)}`;
}

/** @param {string} ic @param {string} txt @param {string} [tone] */
const meta = (ic, txt, tone = "") => el("li", { dataset: { tone } }, icon(ic, 15), el("span", {}, txt));

/** @param {S} j @param {string} col @param {string} lang @param {(key: string, col: string) => void} onMove */
function actions(j, col, lang, onMove) {
  const [k, ic] = ACT[col], who = `${j.task.machine_name}: ${jobTitle(j.task, lang)}`;
  const main = el("button", { type: "button", className: `job-act${col === "done" ? " btn-ghost" : " btn-accent"}`, "aria-label": `${t(k)} · ${who}`, onClick: () => onMove(j.key, nextCol(col)) }, icon(ic, 16), t(k));
  const back = col === "doing" ? el("button", { type: "button", className: "btn-ghost btn-icon", title: t("job_back"), "aria-label": `${t("job_back")} · ${who}`, onClick: () => onMove(j.key, "todo") }, icon("undo", 16)) : null;
  const wo = el("a", { href: `#/workorder/${j.task.machine_id}`, className: "job-wo", "aria-label": `${t("job_wo")} · ${who}` }, t("job_wo"), icon("chevron", 14));
  return el("div", { className: "job-actions" }, main, el("div", { className: "job-sub" }, wo, back));
}

/** @param {S} j @param {string} col @param {string} lang @param {(key: string, col: string) => void} onMove */
function card(j, col, lang, onMove) {
  const tk = j.task, v = tk.verdict;
  const c = el("article", { className: "job-card", draggable: "true", dataset: { key: j.key, col, when: j.when.kind } },
    el("div", { className: "job-top" }, el("span", { className: "job-machine" }, tk.machine_name), v && col !== "done" ? el("span", { className: "verdict-pill", dataset: { verdict: v } }, formatVerdictText(v, t)) : null),
    el("p", { className: "job-title" }, col === "done" ? icon("check", 16) : null, jobTitle(tk, lang)),
    el("ul", { className: "job-meta" }, meta(j.when.kind === "now" ? "alert" : "week", whenText(j.when, lang), j.when.kind), meta("clock", t("job_hours", { h: tk.est_hours })),
      tk.parts?.length ? meta("box", tk.parts.join(", ")) : null),
    actions(j, col, lang, onMove));
  c.addEventListener("dragstart", (e) => { dragKey = j.key; e.dataTransfer?.setData("text/plain", j.key); if (e.dataTransfer) e.dataTransfer.effectAllowed = "move"; requestAnimationFrame(() => c.classList.add("is-dragging")); });
  c.addEventListener("dragend", () => { dragKey = ""; c.classList.remove("is-dragging"); document.querySelectorAll(".board-col.is-over").forEach((x) => x.classList.remove("is-over")); });
  return c;
}

/** @param {HTMLElement} sec @param {string} col @param {(key: string, col: string) => void} onMove */
function dropZone(sec, col, onMove) {
  sec.addEventListener("dragover", (e) => { if (!dragKey) return; e.preventDefault(); if (e.dataTransfer) e.dataTransfer.dropEffect = "move"; sec.classList.add("is-over"); });
  sec.addEventListener("dragleave", (e) => { if (!sec.contains(/** @type {Node | null} */ (e.relatedTarget))) sec.classList.remove("is-over"); });
  sec.addEventListener("drop", (e) => {
    e.preventDefault(); sec.classList.remove("is-over");
    const key = e.dataTransfer?.getData("text/plain") || dragKey, from = cardByKey(key);
    if (key && from && from.dataset.col !== col) onMove(key, col);
  });
}

/** @param {string} col @param {S[]} jobs @param {string} lang @param {(key: string, col: string) => void} onMove */
function column(col, jobs, lang, onMove) {
  const hrs = Math.round(jobs.reduce((h, j) => h + Number(j.task.est_hours || 0), 0) * 10) / 10;
  const list = jobs.length ? jobs.map((j) => el("li", {}, card(j, col, lang, onMove))) : [el("li", { className: "board-empty" }, t(`board_empty_${col}`))];
  const sec = el("section", { className: "board-col", dataset: { col }, "aria-labelledby": `bc-${col}` },
    el("header", { className: "board-col-head" }, el("span", { className: "col-ic" }, icon(COL_ICON[col], 16)), el("h2", { id: `bc-${col}` }, t(`board_${col}`)),
      el("span", { className: "col-count num" }, `${jobs.length}`), el("span", { className: "col-hours num" }, t("job_hours", { h: hrs }))),
    el("ul", { className: "job-list" }, ...list));
  dropZone(sec, col, onMove);
  return sec;
}

/** Phone: one column at a time, picked with count pills. @param {HTMLElement} board @param {Record<string, S[]>} cols */
function mobileSwitch(board, cols) {
  const btns = BOARD_COLS.map((c) => el("button", { type: "button", className: "bs-btn", "aria-pressed": String(c === showCol), onClick: () => {
    showCol = c; board.dataset.show = c; btns.forEach((b, i) => b.setAttribute("aria-pressed", String(BOARD_COLS[i] === c)));
  } }, t(`board_${c}`), el("span", { className: "col-count num" }, `${cols[c].length}`)));
  return el("div", { className: "board-switch", role: "group", "aria-label": t("board_show") }, ...btns);
}

/** @param {Record<string, S[]>} cols @param {string} lang @param {(key: string, col: string) => void} onMove */
export function renderJobBoard(cols, lang, onMove) {
  const move = (/** @type {string} */ k, /** @type {string} */ c) => { showCol = c; onMove(k, c); };
  const board = el("div", { className: "job-board", role: "region", "aria-label": t("week_board_aria"), dataset: { show: showCol } }, ...BOARD_COLS.map((c) => column(c, cols[c], lang, move)));
  return el("div", { className: "stack-sm" }, mobileSwitch(board, cols), board);
}

/** After a move, keep keyboard focus on the moved job and flash it so the eye can follow. @param {string} key */
export function followJob(key) {
  const c = cardByKey(key);
  if (!c) return;
  c.classList.add("just-moved");
  /** @type {HTMLElement | null} */ (c.querySelector(".job-act"))?.focus({ preventScroll: false });
}
