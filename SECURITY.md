# Security Policy

## Threat Model & Boundaries
- **No server-side PII or factory data persistence**: Yantra stores machine profiles, readings, and assessment caches locally in the user's browser (`localStorage`, key `yantra:v1`). The backend processes single-request payloads statelessly in memory.
- **Same-origin only**: CORS is disabled; browser access is limited to same-origin static assets and `/api/*` routes.
- **No `innerHTML`, `eval`, or inline scripts**: All frontend DOM rendering uses `document.createElement` and `textContent`.
- **Content Security Policy & HTTP headers**: Enforced on both FastAPI responses (`app/security/headers.py`) and Vercel edge routes (`vercel.json`):
  - `Content-Security-Policy`: `default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; worker-src 'self'; manifest-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'`
  - `X-Content-Type-Options: nosniff`
  - `Referrer-Policy: strict-origin-when-cross-origin`
  - `Permissions-Policy: microphone=(self), camera=(), geolocation=()`
  - `X-Frame-Options: DENY`
  - `Strict-Transport-Security: max-age=63072000; includeSubDomains; preload`
- **Input validation & abuse limits**:
  - Strict Pydantic v2 schemas (`extra="forbid"`, numeric bounds, string length limits) across every endpoint.
  - Request body limit (`<= 64 KB`, HTTP 413) via `app/security/body_limit.py`.
  - Per-IP sliding-window rate limiter (`120 req/min` per IP by default — one fleet refresh is ~10 calls — HTTP 429) via `app/security/ratelimit.py`.
  - Prompt-injection sanitization (`app/security/sanitize.py`) strips control characters and wraps untrusted text before any optional AI call (Gemini, or Groq as backup). Keys live only in server environment variables (`GEMINI_API_KEY`, `GROQ_API_KEY`), never in the browser or the repo.
- **Deterministic safety guard**: Optional AI text (Gemini or Groq) never touches safety-step wording (`S1–S4`), closing steps (`C1–C2`), numeric thresholds, verdicts, or health scores. Any invalid AI output silently falls back to deterministic templates.

## Supported Versions
| Version | Supported |
| --- | --- |
| `main` (`0.1.0`) | Yes |

## Reporting a Vulnerability
Do not open a public issue for security bugs. Email the maintainers directly with steps to reproduce, affected files/endpoints, and expected impact. We aim to acknowledge within 48 hours.
