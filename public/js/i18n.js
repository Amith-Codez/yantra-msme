// @ts-check
/** Lazy-loaded i18n bundle loader and template formatter. */
/** @type {Record<string, Record<string, string>>} */
const dicts = {};
let lang = "en";

/** @param {string} l @param {(url: string) => Promise<Response>} [fetcher] @returns {Promise<Record<string, string>>} */
export async function loadLanguage(l, fetcher = (u) => fetch(u)) {
  const s = l === "hi" || l === "mr" ? l : "en";
  if (!dicts[s]) { const r = await fetcher(`/i18n/${s}.json`); if (!r.ok) throw new Error(`Missing i18n ${s}`); dicts[s] = await r.json(); }
  lang = s; if (typeof document !== "undefined") document.documentElement.lang = s;
  return dicts[s];
}

/** @param {string} l @param {Record<string, string>} table */
export function setDictForTest(l, table) { dicts[l] = table; lang = l; }

/** @param {string} key @param {Record<string, string | number>} [vars] */
export function t(key, vars = {}) {
  let s = (dicts[lang] || dicts.en || {})[key] || key;
  for (const [k, v] of Object.entries(vars)) s = s.replaceAll(`{${k}}`, String(v));
  return s;
}

export const getActiveLang = () => lang;
