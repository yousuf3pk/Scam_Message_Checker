# High-Level Design (HLD)

**Project:** Scam Message Checker | **Version:** 1.1 | **Date:** 14 December 2026

## 1. System context
```
Chat pages (WhatsApp Web, Gmail, demo chat)       Dashboard (browser)
        |  Chrome extension                              |
        v                                                v
   Background service worker  ------ HTTP/JSON ------>  FastAPI backend ----> Groq API (LLMs)
                                                          |   |
                                                          |   +--> scikit-learn model (in process)
                                                          v
                                                  PostgreSQL (or SQLite)
```

## 2. Components
| Component | Responsibility |
|---|---|
| Chrome extension | Detects incoming messages, scans them, shows badges and the floating result card, keeps counters |
| Dashboard | Checker, Live feed, History, How it works, Extension guide |
| FastAPI layer | Validation, rate limiting, CORS, routes, static files |
| LangGraph | Runs the agents over shared state |
| Extractor agent | Rule-based features and rule_risk |
| ML Classifier agent | TF-IDF + Logistic Regression spam probability |
| Router | Chooses fast or deep path |
| LLM Analyst agent | Red flags, scam type, reasoning, language |
| Verdict agent | Final label, confidence, summary, advice |
| Data layer | SQLAlchemy models for checks and feedback |

## 3. Agent workflow
```
START --> Extractor ------+
   |                      +--> Router --fast--> Verdict --> END
   +----> ML Classifier --+         \
                                     +--deep--> LLM Analyst --> Verdict --> END
```
Extractor and ML Classifier run in parallel. The router sends a message down the **fast** path when ML and rules strongly agree, and down the **deep** path when they disagree or are uncertain (typical for Roman Urdu). Thresholds are constants in the graph code.

## 4. Flows
**Manual check:** the user pastes a message, the browser posts to `/api/check`, the graph runs, the result is saved and returned, and the dashboard renders it.

**Automatic monitoring:** a content script finds a new incoming bubble, the background worker calls `/api/scan`, a badge appears for medium or high risk, and clicking it calls `/api/check?source=...`, which saves the check so it appears in the Live feed.

**Feedback:** the user marks a result correct or wrong, which is saved and included in statistics.

## 5. Deployment
- Local run: virtual environment, Uvicorn, SQLite or a hosted Postgres (for example Neon) through DATABASE_URL.
- Docker Compose: an app container on port 8000 and a postgres:16 container with a health check and a named volume.
- Extension: loaded unpacked in Chrome from the `extension` folder.

## 6. Key design decisions
| Decision | Reason |
|---|---|
| Hybrid ML + LLM | ML is fast and cheap; the LLM adds context and explanations |
| Fast and deep paths | Saves latency and API quota on clear cases |
| Two-tier extension analysis | Cheap triage on every message, full analysis only on demand |
| One service serves API and UI | Simple to run and demo |
| Committed model file | No training or dataset download needed at startup |
| Degraded mode and caching | Keeps the demo working when the LLM is unavailable or rate limited |
| SQLite fallback | The app runs even without Postgres |
| Demo chat page | Reliable, private demonstration independent of real chat sites |

## 7. Limits
The extension reads web chat pages only. It cannot read the phone SMS app or the WhatsApp mobile app. WhatsApp Web has no official hooks, so its adapter depends on the page layout and may need updating.