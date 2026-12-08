// @ts-check
/** Pure planner-board logic: turn the weekly plan into To do / In progress / Done columns using the supervisor's saved job status. */
/** @typedef {Record<string, any>} S */

export const BOARD_COLS = ["todo", "doing", "done"];

/** Stable id of a job across plan reloads. @param {S} task */
export const jobKey = (task) => `${task.machine_id}:${task.task_id}`;

/** Flatten the plan into jobs with "when" info, most urgent first: stop-now jobs, then scheduled slots in time order, then jobs without a slot.
 * @param {S | null} plan @returns {S[]} */
export function planJobs(plan) {
  if (!plan) return [];
  const slots = [...(plan.windows || [])].sort((a, b) => String(a.start).localeCompare(String(b.start)));
  return [
    ...(plan.immediate || []).map((task) => ({ task, when: { kind: "now" } })),
    ...slots.flatMap((w) => (w.tasks || []).map((/** @type {S} */ task) => ({ task, when: { kind: "slot", start: w.start } }))),
    ...(plan.unplaced || []).map((u) => ({ task: u.task, when: { kind: "unplaced", reason: u.reason, extra: u.extra_hours_needed } })),
  ].map((j) => ({ ...j, key: jobKey(j.task) }));
}

/** Split jobs into the three columns; unknown statuses fall back to To do. @param {S[]} jobs @param {Record<string, string>} status */
export function buildBoard(jobs, status) {
  /** @type {Record<string, S[]>} */
  const cols = { todo: [], doing: [], done: [] };
  for (const j of jobs) cols[BOARD_COLS.includes(status[j.key]) ? status[j.key] : "todo"].push(j);
  return cols;
}

/** Progress numbers for the header. @param {Record<string, S[]>} cols */
export function boardSummary(cols) {
  const total = cols.todo.length + cols.doing.length + cols.done.length;
  const hoursLeft = [...cols.todo, ...cols.doing].reduce((h, j) => h + Number(j.task.est_hours || 0), 0);
  return { total, done: cols.done.length, hoursLeft: Math.round(hoursLeft * 10) / 10, pct: total ? Math.round((cols.done.length / total) * 100) : 0 };
}

/** The one-tap next step for a card in each column. @param {string} col */
export const nextCol = (col) => (col === "todo" ? "doing" : col === "doing" ? "done" : "todo");
