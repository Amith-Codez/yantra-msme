const CACHE = "yantra-shell-v15";
const ASSETS = [
  "/", "/index.html", "/manifest.webmanifest", "/icons/icon.svg", "/i18n/en.json", "/i18n/hi.json", "/i18n/mr.json",
  "/styles/tokens.css", "/styles/base.css", "/styles/layout.css", "/styles/components.css", "/styles/motion.css", "/styles/brand.css", "/styles/board.css", "/styles/print.css",
  ...["app", "api", "board", "dom", "format", "i18n", "icons", "plausibility", "router", "store", "voice", "why",
    "components/ai-brief", "components/bottom-sheet", "components/cost-card", "components/crumbs", "components/field-help", "components/job-board", "components/health-ring", "components/load-error", "components/segmented", "components/shell", "components/sparks", "components/stepper", "components/zone-gauge", "components/tabs", "components/toast", "components/tour", "components/trend-chart", "components/verdict-card",
    "views/welcome", "views/fleet", "views/machine", "views/week", "views/workorder", "views/settings", "views/_settings_sections", "views/check", "views/_check_panels"].map((p) => `/js/${p}.js`),
];
self.addEventListener("install", (ev) => ev.waitUntil(caches.open(CACHE).then((c) => c.addAll(ASSETS)).then(() => self.skipWaiting())));
self.addEventListener("activate", (ev) => ev.waitUntil(caches.keys().then((ks) => Promise.all(ks.filter((k) => k !== CACHE).map((k) => caches.delete(k)))).then(() => self.clients.claim())));
async function net1(req) {
  try { const r = await fetch(req); if (r.ok && req.method === "GET") (await caches.open(CACHE)).put(req, r.clone()); return r; }
  catch { return (await caches.match(req)) || new Response(JSON.stringify({ error: { code: "offline", message: "Offline" } }), { status: 503 }); }
}
async function cache1(req) { const hit = await caches.match(req); if (hit) return hit; const r = await fetch(req); if (r.ok) (await caches.open(CACHE)).put(req, r.clone()); return r; }
self.addEventListener("fetch", (ev) => {
  const u = new URL(ev.request.url);
  if (u.origin !== self.location.origin || ev.request.method !== "GET") return;
  ev.respondWith(u.pathname.startsWith("/api/") || ev.request.mode === "navigate" || u.pathname === "/" ? net1(ev.request) : cache1(ev.request));
});
