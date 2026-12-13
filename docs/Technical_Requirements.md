# Technical Requirements Document (TRD)

**Project:** Scam Message Checker | **Version:** 1.1 | **Date:** 14 December 2026

## 1. Technology stack
| Layer | Choice |
|---|---|
| Language | Python 3.11 |
| Web framework | FastAPI served by Uvicorn |
| Agent orchestration | LangGraph with langchain-groq |
| LLM provider | Groq: llama-3.3-70b-versatile (primary), llama-3.1-8b-instant (fallback) |
| ML | scikit-learn TF-IDF (word + character n-grams) + Logistic Regression, saved with joblib |
| Database | PostgreSQL through SQLAlchemy and psycopg2-binary; SQLite fallback when DATABASE_URL is unset |
| Frontend | Vanilla HTML, CSS, JavaScript served by FastAPI (no build step); Mermaid from a CDN |
| Extension | Chrome Manifest V3, vanilla JavaScript |
| Packaging | Virtual environment, or Docker Compose (app + postgres:16) |

## 2. Non-functional requirements
| Category | Requirement |
|---|---|
| Performance | Fast scan about 100 ms; full check a few seconds; cached results near instant |
| Reliability | Degraded mode returns a valid verdict without the LLM; database connection retried about 30 s at startup |
| Security | API key only in environment or `.env` (never committed); message treated as untrusted data; length limit; per-IP rate limits; CORS limited to localhost and chrome-extension origins |
| Privacy | Opt-in monitoring; incoming text only; sent to the configured backend; full checks also send text to the Groq API |
| Portability | Runs with plain Python and SQLite, or with Docker Compose and Postgres |
| Usability | Responsive from 360 px, keyboard accessible, dark mode, reduced-motion respected |

## 3. Configuration
| Variable | Purpose |
|---|---|
| GROQ_API_KEY | Groq authentication |
| DATABASE_URL | Database connection. `postgres://` and `postgresql://` are rewritten to `postgresql+psycopg2://`. SQLite is used if unset. Inside Docker Compose the host is `db`; outside Docker it must not be `db` |
| POSTGRES_USER, POSTGRES_PASSWORD, POSTGRES_DB | Docker Compose database credentials |

## 4. Rate limits and limits on input
| Endpoint | Limit |
|---|---|
| POST /api/check | 20 requests per minute per IP |
| POST /api/scan | 120 requests per minute per IP |
| Message length | 1 to 2000 characters |

## 5. Extension technical decisions
- All network calls go through the background service worker, avoiding mixed-content and CORS problems on https pages.
- Permissions: `storage`, `contextMenus`; host access to `http://localhost/*` and `http://127.0.0.1/*`; the content script matches all pages so the right-click check works anywhere, but automatic scanning runs only on supported sites and only when monitoring is ON.
- Two-tier analysis: `/api/scan` (rules + ML, no LLM) for every message; `/api/check` (full agents) only when the user clicks a badge.

## 6. Testing requirements
- Smoke test: 8 messages (3 English scams, 2 Roman Urdu scams, 2 safe, 1 prompt injection).
- Evaluation on unseen labelled messages: ML-only against the full pipeline.
- Manual tests: examples, feedback, history, degraded mode, backend offline, extension on the demo chat, Live Feed.

## 7. Skills coverage
| Skill | Status | Evidence |
|---|---|---|
| Multi-Agent Systems (LangGraph) | Fully met | Four agents, shared typed state, parallel nodes, conditional router, per-agent trace, Mermaid export |
| FastAPI | Fully met | Pydantic models, validation, dependency injection, lifespan startup, CORS, rate limiting, error handlers, auto docs |
| Generative AI / LLM application development | Fully met | Groq models with fallback, structured JSON output, prompt-injection defence, hybrid ML + LLM design, degraded mode, evaluation |
| PostgreSQL | Met in design; confirm in the demo | SQLAlchemy models, Compose setup, URL normalisation, migration. Run against Postgres (Docker or Neon) to demonstrate it; otherwise SQLite is used |
| Next.js | Not used | Frontend is vanilla JavaScript served by FastAPI by design; the API is frontend-agnostic, so a Next.js client is future work |