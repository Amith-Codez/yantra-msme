// @ts-check
/** Feature-detected Web Speech API helpers. */
/** @type {Record<string, string>} */
const LOC = { en: "en-IN", hi: "hi-IN", mr: "mr-IN" };
const recCtor = () => (typeof window === "undefined" ? null : /** @type {any} */ (window).SpeechRecognition || /** @type {any} */ (window).webkitSpeechRecognition || null);
export const isSpeechInSupported = () => Boolean(recCtor());
export const isSpeechOutSupported = () => typeof window !== "undefined" && "speechSynthesis" in window;

/** @param {string} lang @param {{ onResult: (t: string) => void, onError: () => void, onEnd: () => void }} h */
export function startListening(lang, h) {
  const C = recCtor(); if (!C) return null;
  const r = new C(); r.lang = LOC[lang] || "en-IN"; r.interimResults = false; r.maxAlternatives = 1;
  r.onresult = (/** @type {any} */ ev) => { const txt = ev.results?.[0]?.[0]?.transcript || ""; if (txt) h.onResult(txt); };
  r.onerror = () => h.onError(); r.onend = () => h.onEnd(); r.start();
  return { stop: () => r.stop() };
}

/** @param {string} text @param {string} lang */
export function readAloud(text, lang) {
  if (!isSpeechOutSupported()) return;
  window.speechSynthesis.cancel();
  const u = new SpeechSynthesisUtterance(text); u.lang = LOC[lang] || "en-IN"; window.speechSynthesis.speak(u);
}
