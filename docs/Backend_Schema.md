# Backend Schema

**Project:** Scam Message Checker | **Version:** 1.1 | **Date:** 14 December 2026

Database: PostgreSQL (SQLite fallback). Tables are created at startup; the `source` column is added to older databases by a startup migration.

## 1. Table `checks`
| Column | Type | Notes |
|---|---|---|
| id | integer, primary key, indexed | auto-increment |
| message | text, not null | original user message |
| label | varchar(20), not null | `SAFE` or `SUSPICIOUS` |
| confidence | integer, not null | 0 to 100 |
| ml_score | float, not null | spam probability, 0 to 1 |
| rule_risk | float, not null | rule-based risk, 0 to 1 |
| scam_type | varchar(64), not null | e.g. bank impersonation, or `none` |
| red_flags | JSON, not null | list of strings |
| summary | text, not null | 1 to 2 sentences |
| advice | text, not null | recommended action |
| path | varchar(16), not null | `fast` or `deep` |
| mode | varchar(16), not null | `normal` or `degraded` |
| trace | JSON, not null | list of {agent, output, ms} |
| latency_ms | float, not null | total processing time |
| source | varchar(16), not null, default `web` | web, whatsapp, gmail, demo, selection, popup |
| created_at | timestamp with time zone, not null | default now (UTC) |

## 2. Table `feedback`
| Column | Type | Notes |
|---|---|---|
| id | integer, primary key, indexed | auto-increment |
| check_id | integer, not null, indexed | foreign key to `checks.id`, on delete cascade |
| is_correct | boolean, not null | user's judgement |
| created_at | timestamp with time zone, not null | default now (UTC) |

Relationship: one check has many feedback rows.

## 3. REST API
| Method and path | Purpose | Main response fields |
|---|---|---|
| POST /api/check?source= | Full multi-agent analysis; saves the check | check_id, message, label, confidence, ml_score, rule_risk, scam_type, red_flags, summary, advice, path, mode, highlights, trace, latency_ms, created_at |
| GET /api/check/{id} | One saved check (404 if missing) | same as above |
| POST /api/scan | Fast triage (rules + ML, no LLM, no database write) | risk, level (low, medium, high), ml_score, rule_risk, reasons, ms |
| POST /api/feedback | Save thumbs up or down | id, check_id, is_correct, created_at |
| GET /api/history?limit= | Latest checks (1 to 50) | id, message, label, confidence, scam_type, path, mode, latency_ms, created_at |
| GET /api/feed?limit= | Latest checks with source (1 to 100) | id, message (first 200 chars), label, confidence, scam_type, path, mode, source, created_at |
| GET /api/stats | Aggregates | total_checks, suspicious_count, suspicious_pct, top_scam_types, feedback_total, feedback_accuracy |
| GET /api/graph | Mermaid diagram of the LangGraph (text) | |
| GET /api/metrics | Training and evaluation results | ml, eval |
| GET /health | Database and LLM configuration check | status, db, llm_configured |
| GET / and /demo-chat | Dashboard and demo chat pages | HTML |

## 4. Request rules
- `message`: 1 to 2000 characters. `source`: up to 16 characters.
- Rate limits per IP: 20 per minute for /api/check, 120 per minute for /api/scan (HTTP 429 when exceeded).

## 5. Error format
All errors return JSON `{"error": "<message>"}`. Validation errors (HTTP 422) also include `details`. Other codes: 404 unknown check id, 429 rate limit, 503 on /health when the database is down.

## 6. Scan scoring
`risk = max(0.6 x ml_score + 0.4 x rule_risk, rule_risk)`. Level is **high** at 0.65 or above, **medium** at 0.35 or above, otherwise **low**. Taking the larger of the blend and the rule score lets rules rescue messages that the English-trained classifier misses (for example Roman Urdu).

## 7. Caching
Scan results are cached in memory by the SHA-256 of the trimmed message (cleared when the cache passes 2000 entries). Full-check results are also cached in memory by message hash. No hash column is stored in the database.

## 8. Pydantic models
CheckRequest, CheckResponse, TraceEntry, FeedbackRequest, FeedbackResponse, HistoryItem, StatsResponse, ScanRequest, plus the LLM Analyst output model (red_flags, scam_type, reasoning, language).