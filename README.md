# Yantra (यंत्र)

**Plain-language predictive maintenance & LOTO work-order assistant for Indian MSME shop floors.**

[![CI](https://github.com/Amith-Codez/yantra-msme/actions/workflows/ci.yml/badge.svg)](https://github.com/Amith-Codez/yantra-msme/actions/workflows/ci.yml)

**Live Application:** [https://yantra-msme.vercel.app](https://yantra-msme.vercel.app)

## 60-second tour for judges
The app offers this tour itself on first visit (**Take the tour** or **Skip**; restart it any time from the sidebar or Settings → Preferences).
1. **Open the sample factory**: 8 machines, each with one clear verdict (red = stop now, orange = fix this week, blue = watch, green = healthy).
2. **Tap CNC Lathe 1**: the AI explains *why* in plain words for this exact machine (5.2 mm/s in zone D, bearing 94 °C, motor over its rating), then **Fix now or wait for a breakdown?** shows ₹19,500 planned vs ₹1,62,500 after a breakdown.
3. **Open its work order** and tap **How to do it** under any step: 2–4 practical directions per step. Safety lock-out steps always come first.
4. **This week**: a To do / In progress / Done board that says how much breakdown cost the plan avoids.
5. **Switch to हिंदी or मराठी**: every screen, the AI text and the work order follow.

**Rules decide, AI explains.** The verdict, health score and job steps come from deterministic ISO 10816 rules that are fully tested. Gemini (Groq as backup) only writes the explanation and the directions; it cannot change a verdict, a number, or the safety steps, and the app works without it.

---

## 1. Chosen Vertical
**Chosen vertical: Industries** (discrete manufacturing, CNC job shops, presses, compressors, pumps, and utility motors).

## 2. Problem Identified
Unplanned machine breakdowns cripple small and medium manufacturing workshops:
- Deloitte's predictive-maintenance analysis estimates that poor maintenance strategies can cut a plant's overall productive capacity by **5–20%**. For a small job shop, one surprise stoppage of a bottleneck CNC or press can wipe out the day's margin and miss a delivery date to a large customer (OEM).
- Most MSMEs have no sensors (IoT) and no maintenance software (CMMS). Maintenance is reactive and records live in paper logbooks, because existing tools assume PLC gateways, subscriptions and English-only engineering jargon.
- Without LOTO (Lock-Out / Tag-Out) checklists in local languages, rushed repairs on the shop floor also increase workplace safety hazards.

## 3. Target Audience and Persona
- **Primary Persona — Ramesh, Shop-Floor Supervisor (Pune / Pimpri-Chinchwad SME, 18 machines):** Manages 10–30 machines with 2 maintenance technicians, uses an Android phone in dusty/noisy aisles, occasionally holds a handheld vibration/IR meter, prefers English, **हिंदी (Hindi)**, or **मराठी (Marathi)**, and wants plain answers: *Keep running*, *Fix this week*, or *Stop now*.
- **Secondary Persona — Raju, Maintenance Technician:** Receives printed or WhatsApp-shared work orders with safety isolation steps first, checks, parts needed, and voice readout (`🔊`) while wearing oil-resistant gloves.

## 4. Proposed Solution
Yantra turns a single handheld meter reading—or a 30-second sensory **Quick Check**—into:
1. A traffic-light verdict (**Healthy / Watch / Fix This Week / Stop Now**) and **0–100 Health Score**.
2. Days-to-next-zone trend forecasting and per-machine normal baseline drift alerts.
3. A capacity- and deadline-aware **This Week** maintenance plan for Sunday/Wednesday downtime windows.
4. A **Lock-Out / Tag-Out (LOTO) safety-first work order** (`S1–S4`, checks, tasks, `C1–C2`) ready for voice readout, print, copy, or one-tap **WhatsApp share** in English, Hindi, or Marathi, with **"How to do it" directions** under every step.
5. A plain-language **"why"** written fresh by AI for each machine's exact numbers, while the verdict itself always comes from the rules.
6. A **"Fix now or wait for a breakdown?"** money comparison per machine, and the breakdown cost the week's plan avoids, from the owner's own loss per hour.
7. A **To do / In progress / Done** planner board and a built-in 60-second guided tour for first-time users.

## 5. Approach and Logic

### Deterministic Engine Pipeline (`app/domain/`)
For every machine and reading history, the pure backend engine runs in strict sequence:
1. **Zone Classification (`zones.py`)**: Compares vibration RMS (`mm/s`) against the machine's OEM `custom_limits` or ISO class thresholds (`A`, `B`, `C`, `D`). Quick Checks map sensory answers cautiously (`confidence: "low"`). Breakdown reports force Zone `D`.
2. **Trend Forecast (`trend.py`)**: Fits ordinary least-squares regression over chronological meter readings, computing `slope_per_day` (`mm/s/day`) and `days_to_next_zone` toward the next higher threshold (`B`, `C`, or `D`).
3. **Baseline Comparison (`baseline.py`)**: Compares the latest reading against the machine's saved healthy baseline (or median of early healthy readings) to flag sudden shifts even inside Zone B.
4. **Rule Engine & Fault Attribution (`rules_engine.py`, `faults.py`)**: Evaluates data-driven JSON fault rules (`app/data/faults.json`) and attaches verifiable numeric `evidence` items.
5. **Health Score (`health.py`)**: Combines zone penalties, thermal rise over ambient, motor current over rated amps, bearing/electrical faults, overdue service hours, and breakdown status clamped to `[0, 100]`.
6. **Verdict (`verdict.py`)**: Applies deterministic stop/fix/watch/healthy rules based on zone, faults, temperature, overdue service, and imminent escalation (`<= 7 days`).
7. **Risk & Weekly Scheduler (`risk.py`, `scheduler.py`)**: Ranks urgency (`priority = likelihood * consequence`, factoring bottlenecks, no-standby, and downtime cost), isolates `STOP_NOW` work into `immediate`, and packs `FIX_THIS_WEEK` / `WATCH` tasks into maintenance windows by earliest deadline without exceeding `window.hours * technicians`.
8. **Safety-Locked Work Order (`workorder.py`)**: Prepends `S1–S4` LOTO safety steps and appends `C1–C2` verification steps from `app/data/safety.json`.

### Vibration Thresholds (`app/data/machine_classes.json`)
| Machine Class | Zone A/B (`mm/s`) | Zone B/C (`mm/s`) | Zone C/D (`mm/s`) | Service Interval (h) | Source Citation |
| --- | --- | --- | --- | --- | --- |
| `small_motor` | `0.71` | `1.8` | `4.5` | `2000` | ISO 10816-1 Class I (machines up to 15 kW) |
| `medium_rigid` | `1.4` | `2.8` | `4.5` | `2000` | ISO 10816-3 / ISO 20816-3 Group 2, rigid foundation |
| `medium_flexible` | `2.3` | `4.5` | `7.1` | `1500` | ISO 10816-3 / ISO 20816-3 Group 2, flexible foundation |
| `large_rigid` | `2.3` | `4.5` | `7.1` | `1500` | ISO 10816-3 / ISO 20816-3 Group 1, rigid foundation |

*Every machine may also supply OEM `custom_limits` (`0 < ab < bc < cd <= 50`), which override class defaults everywhere.*

### Why rules live in data, not code
Yantra strictly separates diagnostic knowledge from Python control flow so domain parameters remain transparent, auditable, and customizable:
- **User data stays on the shop floor**: Machine inventory, readings, maintenance windows, and overrides live cleanly in browser `localStorage` (`yantra:v1`) with JSON backup and CSV bulk import—no vendor lock-in.
- **Per-machine normal baseline**: Supervisors can lock *"Set this reading as normal"* on any machine (`baseline_vibration_rms`, `baseline_temp_rise_c`) so old or uniquely mounted machines are judged against their own healthy baseline as well as ISO bands.
- **Cited, overridable reference rules**: Fault predicates (`faults.json`), LOTO steps (`safety.json`), and ISO machine classes (`machine_classes.json`) are stored as structured JSON rather than buried `if/elif` chains, with explicit standard citations (`source_note`) and OEM `custom_limits` overrides.
- **Schema-validated & tested**: Startup `lru_cache` loaders validate every rule file against strict Pydantic schemas (`app/adapters/_data_schemas.py`, `app/adapters/_rule_schemas.py`), backed by exhaustive unit and property tests (`tests/unit/`, `tests/property/`).

### "The LLM never decides"
AI (`app/adapters/ai/`): Gemini (`gemini-3.5-flash-lite`) first, Groq (`openai/gpt-oss-120b`) as backup, built-in templates if neither answers. **The rules decide; the AI only explains and guides:**
- **Why this verdict**: `POST /api/explain` sends the engine's labelled facts (zone, limits, trend, baseline, temperatures, current, likely faults) and the AI writes a fresh plain-language summary, reasons and first action for that exact situation. It cannot change the verdict or any number.
- **Work-order directions**: the AI adds 2–4 practical "how to do it" sub-steps to every step (tool, what to look for, good vs bad, when to call the supervisor) and may rephrase `CHK-*` / `TSK-*` wording in EN/HI/MR. It **never** modifies `S1–S4` safety steps, `C1–C2` closing steps, hours, parts, health scores, or verdicts. Any response that alters step IDs/counts or drops safety content is rejected automatically in favor of deterministic templates.
- **Voice notes**: Gemini acts as an optional fallback only after deterministic EN/HI/MR speech parsing (`app/domain/voice_parse.py`). Every parsed value lands in an editable draft sheet requiring supervisor confirmation before saving.

---

## 6. Technology Stack
- **Backend**: Python 3.12, FastAPI, Uvicorn, Pydantic v2, pydantic-settings
- **AI (optional)**: Google Gemini `gemini-3.5-flash-lite` via `google-genai`; Groq `openai/gpt-oss-120b` as backup (OpenAI-compatible REST over the standard library, no extra dependency); deterministic templates when neither answers
- **Frontend**: Framework-free ES Modules (`// @ts-check` + JSDoc), no build step, modular CSS (light/dark themes, SVG gauge and trend chart, native `<dialog>` sheets, Web Speech API, Service Worker PWA). About **48 KB gzipped** JS + CSS in total
- **Verification**: pytest + Hypothesis + coverage, Ruff (`check` + `format`), `mypy --strict`, Node built-in test runner (`node --test`), ESLint
- **Architecture**: diagram, layer rules and decision records in [15. Architecture](#15-architecture)

---

## 7. How It Works & Usage Walkthrough
1. **Get started (inside the app)**: The app opens straight on the Shop Floor screen. Choose **English**, **हिंदी**, or **मराठी**, then tap **Try the sample factory** (8 realistic machines) or add your own fleet.
2. **Fleet Board**: Priority-sorted cards highlight any `STOP_NOW` emergency banner at the top. Try `+7 days` simulation (`⏩`) to watch drifting bearings escalate and `Undo` (`↩️`) to revert mistakes.
3. **Check a Machine (`🩺`)**: Opens an accessible bottom sheet with **Quick Check** (sensory icons), **Meter** (vibration, bearing/ambient temp, amps, hours + real-time unit/typo plausibility hints), **Speak** (Web Speech mic or typed note), and instant **Report Breakdown**. Works offline via Service Worker queue.
4. **Machine Detail**: ISO zone gauge, AI explanation of the verdict with a "Do first" action, **Fix now vs. breakdown** cost card, SVG vibration trend across Zones A–D with an accessible readings table, *Normal Level* baseline setter, OEM limits, and evidence-backed fault list.
5. **This Week (`🗓️`)**: Technician headcount stepper, the breakdown cost the plan avoids, and a **To do / In progress / Done** board (tap or drag) with free maintenance slots and capacity meters.
6. **Work Order (`📋`)**: Safety steps `S1–S4` first, checks and repair tasks with **How to do it** directions, `C1–C2` closing steps, EN/HI/MR toggle, `🔊 Read Aloud`, `📲 Share on WhatsApp`, `🖨️ Print`, and `📋 Copy`.
7. **Settings (`⚙️`)**: Toggle theme, add machines with OEM limits, configure maintenance windows, import readings from CSV with row-by-line error reporting, export JSON backup, or reset.
8. **Guided tour**: offered once on first visit (**Take the tour** / **Skip**), and available any time from the sidebar or Settings.

---

## 8. Running Locally & Deployment

### Local Development
```bash
make install
npm install --no-audit --no-fund
cp .env.example .env   # optional: GEMINI_API_KEY and/or GROQ_API_KEY (works without them)
make run               # opens http://127.0.0.1:8000
```

### Verification Suite
```bash
make check             # runs ruff check/format, mypy --strict, pytest (>=95% cov), node --test, eslint
```

### Deployment (Vercel)
- **Vercel**: Configured via `vercel.json` (`@vercel/python` for `api/index.py`, static `public/`, edge security headers). Set `GEMINI_API_KEY` and `GROQ_API_KEY` as Vercel environment variables (never in the repo). Live at [https://yantra-msme.vercel.app](https://yantra-msme.vercel.app).

---

## 9. Assumptions and Limitations
- Default machine class thresholds reflect ISO 10816 / ISO 20816 reference guidance; **always follow the machine OEM manual** (`custom_limits` supported per machine).
- **Quick Check** without a vibration meter provides conservative **low-confidence** screening and explicitly advises measuring with a meter.
- **Low-confidence hand checks can escalate but never clear a measured fault within 14 days.**
- Yantra processes manually entered, voice-transcribed, or CSV-imported readings; it does **not** connect directly to live industrial fieldbus/IIoT sensors in v0.1.0.
- Yantra is an advisory decision-support aid, **not a SIL/PL safety-certified control system**.
- Cost figures are **estimates** from the owner's own loss per hour; a breakdown repair is assumed to take 3× the planned time plus 16 h waiting for parts (shown on the card).
- AI text depends on free-tier API availability; when it is slow or down, the app shows the built-in rule-based text instead, and every decision is unchanged.
- Rule files (ISO limits, faults, safety steps) are versioned in the repo and changed only through reviewed commits with tests; they are deliberately **not** rewritten automatically by AI.

---

## 10. Live Application
- **URL:** [https://yantra-msme.vercel.app](https://yantra-msme.vercel.app)

---

## 11. Scorecard
| Criterion | What is Implemented | Key Files |
| --- | --- | --- |
| **1. Problem Fit & Industrial Value** | Plain-language shop-floor checks (Quick Check, Meter, Voice, CSV), EN/HI/MR UI, LOTO work orders with directions, WhatsApp sharing, capacity-aware scheduling, fix-now vs. breakdown cost | [public/index.html](public/index.html), [public/i18n/](public/i18n/), [app/data/](app/data/), [public/js/components/cost-card.js](public/js/components/cost-card.js) |
| **2. Deterministic Logic & Safety** | Pure ISO/OEM zone engine, OLS trend forecast, baseline comparison, JSON fault rules with evidence, mandatory `S1–S4` & `C1–C2` work-order framing | [app/domain/](app/domain/), [app/adapters/data_loader.py](app/adapters/data_loader.py) |
| **3. Safe, Bounded AI Usage** | Gemini → Groq → template chain limited to explaining verdicts, step directions and secondary voice parsing, guarded by prompt-injection sanitization, schema checks, caching, and template fallback | [app/adapters/ai/](app/adapters/ai/), [app/security/sanitize.py](app/security/sanitize.py) |
| **4. Accessibility & Craft** | WCAG 2.2 AA contrast, 56 px touch targets, skip link, `<dialog>` modal sheets, SVG chart + table alt, prefers-reduced-motion, guided tour, offline PWA, ~48 KB gzipped JS+CSS | [public/styles/](public/styles/), [public/js/](public/js/), [public/sw.js](public/sw.js) |
| **5. Security & Reliability** | Same-origin CSP/HSTS/XFO headers, 64 KB body limit (413), per-IP rate limit (429), strict Pydantic `extra="forbid"`, zero server PII | [app/security/](app/security/), [app/api/schemas.py](app/api/schemas.py), [vercel.json](vercel.json) |
| **6. Testing & Maintainability** | Strict Ruff/mypy/ESLint budgets (<=200 lines/file, <=30/fn), Hypothesis property invariants, >=95% Python test coverage, Node JS tests, CI workflow | [tests/](tests/), [Makefile](Makefile), [.github/workflows/ci.yml](.github/workflows/ci.yml) |

---

## 12. Requirements Traceability
| Requirement | Feature | Files | Tests |
| --- | --- | --- | --- |
| ISO / OEM Vibration Zoning | Zone A–D evaluation & OEM overrides | [app/domain/zones.py](app/domain/zones.py), [app/data/machine_classes.json](app/data/machine_classes.json) | [tests/unit/test_zones_quick_check.py](tests/unit/test_zones_quick_check.py) |
| No-Meter Screening | 4-tap sensory Quick Check | [app/domain/quick_check.py](app/domain/quick_check.py), [public/js/views/_check_panels.js](public/js/views/_check_panels.js) | [tests/unit/test_zones_quick_check.py](tests/unit/test_zones_quick_check.py) |
| Trend & Baseline Alerts | OLS slope, days-to-next-zone, normal baseline shift | [app/domain/trend.py](app/domain/trend.py), [app/domain/baseline.py](app/domain/baseline.py) | [tests/unit/test_trend.py](tests/unit/test_trend.py), [tests/unit/test_baseline_rules_custom_limits.py](tests/unit/test_baseline_rules_custom_limits.py) |
| Data-Driven Faults & Health | JSON rule predicates, health score, Stop/Fix/Watch verdict | [app/domain/rules_engine.py](app/domain/rules_engine.py), [app/domain/health.py](app/domain/health.py), [app/domain/verdict.py](app/domain/verdict.py) | [tests/unit/test_faults_health_verdict.py](tests/unit/test_faults_health_verdict.py), [tests/property/test_engine_properties.py](tests/property/test_engine_properties.py) |
| Weekly Planning | Risk prioritization & capacity-constrained bin packing | [app/domain/risk.py](app/domain/risk.py), [app/domain/scheduler.py](app/domain/scheduler.py), [public/js/views/week.js](public/js/views/week.js) | [tests/unit/test_risk_scheduler.py](tests/unit/test_risk_scheduler.py) |
| Multilingual LOTO Work Orders | `S1–S4`, checks, tasks, `C1–C2`, EN/HI/MR + WhatsApp + TTS | [app/domain/workorder.py](app/domain/workorder.py), [public/js/views/workorder.js](public/js/views/workorder.js) | [tests/unit/test_workorder_voice.py](tests/unit/test_workorder_voice.py), [tests/service/test_services.py](tests/service/test_services.py) |
| Plausibility & CSV Batch | Real-time meter hints & line-by-line CSV parser | [public/js/plausibility.js](public/js/plausibility.js), [public/js/views/_settings_sections.js](public/js/views/_settings_sections.js) | [tests/js/plausibility.test.mjs](tests/js/plausibility.test.mjs) |
| Hand check can't clear a measured fault | 14-day measured-evidence hold | [app/domain/quick_check.py](app/domain/quick_check.py), [app/domain/constants.py](app/domain/constants.py) | [tests/property/test_hold_property.py](tests/property/test_hold_property.py) |
| AI explains, never decides | Gemini → Groq → template chain, labelled facts, output validation, safety wording locked | [app/adapters/ai/](app/adapters/ai/), [app/domain/insight.py](app/domain/insight.py), [app/api/routes_explain.py](app/api/routes_explain.py) | [tests/adapters/](tests/adapters/) |
| Cost of waiting | Fix now vs. breakdown per machine; plan savings per week | [public/js/components/cost-card.js](public/js/components/cost-card.js), [public/js/views/week.js](public/js/views/week.js) | [tests/js/cost.test.mjs](tests/js/cost.test.mjs) |
| Planner board & guided tour | To do / In progress / Done; first-visit tour with Skip | [public/js/board.js](public/js/board.js), [public/js/components/tour.js](public/js/components/tour.js) | [tests/js/board.test.mjs](tests/js/board.test.mjs), [tests/js/tour.test.mjs](tests/js/tour.test.mjs) |
| API Contracts & Hardening | 8 FastAPI endpoints, error envelopes, security headers | [app/api/](app/api/), [app/security/](app/security/) | [tests/api/](tests/api/), [tests/security/test_security.py](tests/security/test_security.py) |

---

## 13. Testing Evidence & Sample I/O
Run the full verification suite:
```bash
make check
```
This executes:
- `ruff check app tests` & `ruff format --check app tests`
- `mypy app tests` (`--strict`)
- `pytest --cov=app --cov-report=term-missing --cov-fail-under=95`: **87 tests** (unit, Hypothesis property, service, API, AI adapter, and security), **97% coverage**
- `node --test tests/js/*.test.mjs`: **37 frontend tests** across 10 files (store, planner board, cost, tour, charts, i18n key parity in EN/HI/MR)
- `eslint public tests/js`: file ≤ 200 lines, function ≤ 30 lines, complexity ≤ 8, no `innerHTML`

GitHub Actions runs the same checks on every push (badge at the top).

**Sample: `POST /api/assess`** for CNC Lathe 1 (last 3 sample readings; response trimmed):
```text
request:  machine { id: "cnc-lathe-1", machine_class: "medium_rigid", rated_current_a: 20, criticality: { bottleneck: true, downtime_cost_per_hour: 6500 } }
          readings [ ..., { mode: "meter", vibration_rms: 5.2, bearing_temp_c: 94, ambient_temp_c: 32, current_a: 21, hours_since_service: 1650 } ]
response: verdict "STOP_NOW", health 0, zone "D", confidence "high",
          trend { status: "worsening", slope_per_day: 0.225 },
          faults [ { fault_id: "bearing_failure", evidence: [ zone_rank 3 ≥ 3, temp_level critical ] } ],
          risk { likelihood: 1.0, consequence: 5, priority: 5.0 }, repair_hours 3.0
```

---

## 14. Accessibility, Security & Roadmap
- **Accessibility**: Follows WCAG 2.2 AA (`>= 4.5:1` contrast in light & dark workbench modes, `56 px` minimum touch targets, skip link, semantic landmarks, screen-reader live regions, table data alternative for every SVG trend chart, and `@media (prefers-reduced-motion: no-preference)` animations).
- **Security**: Details in [SECURITY.md](SECURITY.md) — strict CSP, no `innerHTML`, no server storage, rate-limited endpoints, and bounded AI usage.
- **Future Roadmap**:
  1. **WhatsApp Business bot** for morning shift check-in reminders and instant PDF/image work orders.
  2. **IVR voice-call check-ins** for workshops where operators use feature phones or hands-free calls.
  3. **Bluetooth vibration sensors (BLE)** for direct one-tap RMS & FFT spectrum ingestion into `/api/assess`.

---

## 15. Architecture
### System Overview
```mermaid
flowchart TD
    UI["Browser PWA (public/js + public/i18n)"] -->|"HTTPS JSON (Same-Origin)"| MW["Security Middleware (Headers, 64 KB body limit, 120 req/min)"]
    MW --> API["FastAPI Routers (app/api)"]
    API --> SVC["Application Services (app/services)"]
    SVC --> ENG["Pure Reliability Engine (app/domain)"]
    SVC --> DATA["Validated JSON Rules & Catalog (app/data)"]
    SVC -->|"Explain verdict, step directions, voice fallback"| AI["AI chain: Gemini, then Groq, then templates + cache (app/adapters/ai)"]
    UI <-->|"yantra:v1 + Offline Queue"| LS["Browser localStorage + Service Worker"]
```

### Layer Rules
1. **Domain (`app/domain/`)**: Zero external I/O, zero HTTP/framework imports, zero LLM dependencies. Pure deterministic functions operate on domain dataclasses and validated rule tables (`app/domain/rules_engine.py`).
2. **Adapters (`app/adapters/`)**: Loads and schema-validates `app/data/*.json` once at startup (`lru_cache`), and wraps optional AI calls (Gemini, then Groq via `FallbackModel`) behind strict output validation, TTL caching, 8 s timeouts, and fail-safe template fallback.
3. **Services (`app/services/`)**: Orchestrates pure domain calls, reads cached rules via `DataLoader` protocol, and calls the AI only to explain a decided verdict (`explain_machine`), add step directions (`polish_workorder`), or extract values from speech (`parse_voice`).
4. **API & Security (`app/api/`, `app/security/`)**: Validates all requests with strict Pydantic v2 (`extra="forbid"`), enforces body size and per-IP rate limits, attaches strict CSP/HSTS headers, and returns uniform `{ error: { code, message, detail? } }` envelopes.
5. **Frontend (`public/`)**: Framework-free ES modules (`// @ts-check` + JSDoc), DOM construction via `textContent` / `createElement` only, responsive 56 px touch targets, EN/HI/MR runtime bundles, and `localStorage` + Service Worker offline persistence.

### Architecture Decision Records (ADRs)

#### ADR-1: "The LLM never decides"
- **Decision**: Zones, trends, baseline shifts, fault matches, health scores, verdicts, risk priority, weekly scheduling, and safety checklists (`S1–S4`, `C1–C2`) are computed exclusively by deterministic code over versioned JSON rules in `app/domain/` and `app/data/`.
- **Why**: Plant safety and stop/run decisions cannot be left to stochastic text generation or fail when internet/API keys are unavailable on the shop floor. The AI receives labelled facts the engine already computed and only writes explanations and directions. Its output is validated: step IDs and order must match, safety (`S1–S4`) and closing (`C1–C2`) wording is kept from Yantra's rules, and any failure falls back to templates.

#### ADR-2: Stateless backend + `localStorage` shop-floor state
- **Decision**: Keep FastAPI stateless; store machine lists, readings, maintenance windows, and pending offline checks in browser `localStorage` (`yantra:v1`) with JSON export/import and CSV bulk import.
- **Why**: Zero login friction for non-technical MSME supervisors, instant Vercel serverless cold-start compatibility, offline resilience in factory dead zones, and zero server-side storage of private factory data.

#### ADR-3: Framework-free Vanilla JS + Modular CSS
- **Decision**: Author `public/js/` as native ES modules checked via `// @ts-check` and ESLint without bundlers or frontend frameworks.
- **Why**: Keeps total JS+CSS at about 48 KB gzipped with no build step, loads fast on budget Android phones over 3G/4G shop-floor connections, avoids build-chain rot, and gives direct control over WCAG 2.2 AA semantics, `<dialog>` focus management, and SVG accessibility.
