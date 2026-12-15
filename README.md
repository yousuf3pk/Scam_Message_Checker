# Scam Message Checker

A local multi-agent SMS & WhatsApp scam detector powered by **scikit-learn**, **LangGraph**, **Groq**, **FastAPI**, and **PostgreSQL** (with automatic SQLite fallback).

## Quick Start (Docker Compose — 3 commands)

```bash
cp .env.example .env
# Edit .env and set your GROQ_API_KEY
docker compose up --build
```

Open **http://localhost:8000** (or **http://localhost:8000/docs** for Swagger UI).

## No-Docker Fallback (Local Python venv + SQLite)

If Docker is unavailable or fails, the app automatically falls back to SQLite (`sqlite:///./local.db`) when `DATABASE_URL` is unset:

```bash
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS/Linux:        source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Set `GROQ_API_KEY` in `.env` (or leave unset to test automatic degraded ML+rules mode).

## Environment Variables

| Variable | Description | Default / Example |
|---|---|---|
| `GROQ_API_KEY` | Groq API key for Llama 3.3 70B & 3.1 8B | Required for live LLM mode; falls back to degraded ML+rules mode if missing |
| `POSTGRES_USER` | PostgreSQL username | `scam` |
| `POSTGRES_PASSWORD` | PostgreSQL password | `scam` |
| `POSTGRES_DB` | PostgreSQL database name | `scamdb` |
| `DATABASE_URL` | SQLAlchemy DB URL (`postgres://` and `postgresql://` auto-normalized) | `postgresql+psycopg2://scam:scam@db:5432/scamdb` (or `sqlite:///./local.db` if unset) |

## Resetting the Database

- **Docker Compose (PostgreSQL):**
  ```bash
  docker compose down -v
  docker compose up --build
  ```
- **Local SQLite fallback:** delete `local.db` and restart `uvicorn`.

## Architecture Diagram

```mermaid
graph TD;
	__start__([__start__])
	extractor(extractor)
	ml_classifier(ml_classifier)
	router(router)
	llm_analyst(llm_analyst)
	verdict(verdict)
	__end__([__end__])
	__start__ --> extractor;
	__start__ --> ml_classifier;
	extractor --> router;
	ml_classifier --> router;
	router -.-> llm_analyst;
	router -.-> verdict;
	llm_analyst --> verdict;
	verdict --> __end__;
```
## Design & Documentation

- **[High-Level Design (HLD)](docs/High_Level_Design.md):** System context, FastAPI backend, LangGraph multi-agent workflow (parallel Extractor & ML Classifier, Router, LLM Analyst, Verdict), tools, database, flows, deployment, and limitations.
- **[Low-Level Design (LLD)](docs/Low_Level_Design.md):** Detailed component and implementation design.
- **[Product Requirements Document (PRD)](docs/Product_Requirements.md):** Problem statement, target users, goals and non-goals, user stories (`US1`–`US8`), functional requirements (`FR1`–`FR19`), success metrics, and risk mitigations.
- **[UI/UX Brief](docs/UI_UX_Brief.md):** Dashboard views (`#checker`, `#feed`, `#history`, `#how`, `#ext`), Chrome extension UI (340 px popup, badges, Shadow DOM card, `ON` toolbar badge), UI states, accessibility, and copy guidelines.

### High-Level Design Diagram

![Scam Message Checker High-Level Design](docs/hld.png)
```[cite: 7]
