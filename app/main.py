"""FastAPI application for Scam Message Checker."""

from __future__ import annotations

import hashlib
import json
import os
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from pathlib import Path
from threading import Lock

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import func, text
from sqlalchemy.orm import Session
import hashlib
from pydantic import BaseModel, Field

load_dotenv()

from app.agents.extractor import extract_features  # noqa: E402
from app.agents.ml_classifier import load_model, predict_spam_probability  # noqa: E402
from app.db import CheckRecord, FeedbackRecord, get_db, init_db  # noqa: E402
from app.graph import get_mermaid_diagram, run_scam_check  # noqa: E402
from app.schemas import (  # noqa: E402
    CheckRequest,
    CheckResponse,
    FeedbackRequest,
    FeedbackResponse,
    HistoryItem,
    StatsResponse,
)

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
ML_METRICS_PATH = BASE_DIR / "ml" / "metrics.json"
EVAL_RESULTS_PATH = BASE_DIR / "eval" / "results.json"

# Simple in-memory per-IP sliding-window rate limiter (20 requests / 60s)
# Per-IP sliding-window limits (requests per 60 s): full checks are LLM-backed, scans are cheap
RATE_LIMITS = {"check": 20, "scan": 120}
RATE_LIMIT_WINDOW_S = 60.0
_rate_buckets: dict[tuple[str, str], deque[float]] = defaultdict(deque)
_rate_lock = Lock()


def _check_rate_limit(client_ip: str, kind: str = "check") -> None:
    max_requests = RATE_LIMITS[kind]
    now = time.monotonic()
    with _rate_lock:
        bucket = _rate_buckets[(client_ip, kind)]
        while bucket and now - bucket[0] > RATE_LIMIT_WINDOW_S:
            bucket.popleft()
        if len(bucket) >= max_requests:
            raise HTTPException(
                status_code=429,
                detail=f"Rate limit exceeded (max {max_requests} per minute). Please wait a moment.",
            )
        bucket.append(now)


def _ensure_source_column() -> None:
    """Add checks.source to databases created before the extension existed."""
    from sqlalchemy import inspect

    gen = get_db()
    db = next(gen)
    try:
        cols = [c["name"] for c in inspect(db.get_bind()).get_columns("checks")]
        if "source" not in cols:
            db.execute(text("ALTER TABLE checks ADD COLUMN source VARCHAR(16) NOT NULL DEFAULT 'web'"))
            db.commit()
    finally:
        gen.close()


def _ensure_source_column() -> None:
    """Add checks.source to databases created before the extension existed."""
    from sqlalchemy import inspect

    gen = get_db()
    db = next(gen)
    try:
        cols = [c["name"] for c in inspect(db.get_bind()).get_columns("checks")]
        if "source" not in cols:
            db.execute(text("ALTER TABLE checks ADD COLUMN source VARCHAR(16) NOT NULL DEFAULT 'web'"))
            db.commit()
    finally:
        gen.close()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize DB tables and warm up ML model on startup."""
    init_db(max_wait_seconds=30.0)
    _ensure_source_column()
    load_model()
    yield


app = FastAPI(
    title="Scam Message Checker",
    description="Multi-agent SMS & WhatsApp scam detector using scikit-learn + LangGraph + Groq.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"^(chrome-extension://.*|https?://(localhost|127\.0\.0\.1)(:\d+)?)$",
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(HTTPException)
async def http_exception_handler(_request: Request, exc: HTTPException):
    return JSONResponse(status_code=exc.status_code, content={"error": exc.detail})


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(_request: Request, exc: RequestValidationError):
    first = exc.errors()[0] if exc.errors() else {"msg": "Invalid request"}
    return JSONResponse(
        status_code=422,
        content={
            "error": f"Validation error: {first.get('msg', 'Invalid input')}",
            "details": jsonable_encoder(exc.errors()),
        },
    )


if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/", include_in_schema=False)
def serve_index():
    """Serve the single-page frontend."""
    index_path = STATIC_DIR / "index.html"
    if not index_path.exists():
        return JSONResponse(status_code=404, content={"error": "Frontend not found."})
    return FileResponse(index_path)

@app.get("/demo-chat", include_in_schema=False)
def serve_demo_chat():
    """Fake WhatsApp-style page used to demo the extension reliably."""
    page = STATIC_DIR / "demo-chat.html"
    if not page.exists():
        return JSONResponse(status_code=404, content={"error": "demo-chat.html not created yet."})
    return FileResponse(page)

@app.get("/health")
def health(db: Session = Depends(get_db)):
    """Health check verifying database connectivity."""
    try:
        db.execute(text("SELECT 1"))
    except Exception as exc:  # noqa: BLE001
        return JSONResponse(
            status_code=503,
            content={"status": "error", "error": f"Database unavailable: {exc}"},
        )
    return {
        "status": "ok",
        "db": "connected",
        "llm_configured": bool(os.getenv("GROQ_API_KEY", "").strip()),
    }


@app.post("/api/check", response_model=CheckResponse)
def check_message(
    payload: CheckRequest,
    request: Request,
    source: str = Query(default="web", max_length=16),
    db: Session = Depends(get_db),
):
    """Run the multi-agent scam analysis pipeline and persist the check."""
    client_ip = request.client.host if request.client else "unknown"
    _check_rate_limit(client_ip)

    result = run_scam_check(payload.message)
    record = CheckRecord(
        message=payload.message,
        label=result["label"],
        confidence=result["confidence"],
        ml_score=result["ml_score"],
        rule_risk=result["rule_risk"],
        scam_type=result["scam_type"],
        red_flags=result["red_flags"],
        summary=result["summary"],
        advice=result["advice"],
        path=result["path"],
        mode=result["mode"],
        trace=result["trace"],
        latency_ms=result["latency_ms"],
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    return CheckResponse(
        check_id=record.id,
        message=record.message,
        label=record.label,
        confidence=record.confidence,
        ml_score=record.ml_score,
        rule_risk=record.rule_risk,
        scam_type=record.scam_type,
        red_flags=record.red_flags,
        summary=record.summary,
        advice=record.advice,
        path=record.path,
        mode=record.mode,
        highlights=result.get("highlights", []),
        trace=record.trace,
        latency_ms=record.latency_ms,
        created_at=record.created_at,
    )


@app.post("/api/feedback", response_model=FeedbackResponse)
def submit_feedback(payload: FeedbackRequest, db: Session = Depends(get_db)):
    """Record user thumbs-up/thumbs-down feedback for a check."""
    check = db.query(CheckRecord).filter(CheckRecord.id == payload.check_id).first()
    if not check:
        raise HTTPException(status_code=404, detail=f"Check id {payload.check_id} not found.")

    fb = FeedbackRecord(check_id=payload.check_id, is_correct=payload.is_correct)
    db.add(fb)
    db.commit()
    db.refresh(fb)
    return FeedbackResponse(
        id=fb.id,
        check_id=fb.check_id,
        is_correct=fb.is_correct,
        created_at=fb.created_at,
    )


@app.get("/api/history", response_model=list[HistoryItem])
def get_history(limit: int = Query(default=10, ge=1, le=50), db: Session = Depends(get_db)):
    """Return most recent scam checks."""
    rows = (
        db.query(CheckRecord)
        .order_by(CheckRecord.id.desc())
        .limit(limit)
        .all()
    )
    return [
        HistoryItem(
            id=r.id,
            message=r.message,
            label=r.label,
            confidence=r.confidence,
            scam_type=r.scam_type,
            path=r.path,
            mode=r.mode,
            latency_ms=r.latency_ms,
            created_at=r.created_at,
        )
        for r in rows
    ]


@app.get("/api/stats", response_model=StatsResponse)
def get_stats(db: Session = Depends(get_db)):
    """Return aggregate counts, suspicious percentage, top scam types, and feedback accuracy."""
    total_checks = db.query(func.count(CheckRecord.id)).scalar() or 0
    suspicious_count = (
        db.query(func.count(CheckRecord.id))
        .filter(CheckRecord.label == "SUSPICIOUS")
        .scalar()
        or 0
    )
    suspicious_pct = round((suspicious_count / total_checks) * 100, 1) if total_checks else 0.0

    scam_rows = (
        db.query(CheckRecord.scam_type, func.count(CheckRecord.id).label("cnt"))
        .filter(CheckRecord.label == "SUSPICIOUS", CheckRecord.scam_type != "none")
        .group_by(CheckRecord.scam_type)
        .order_by(func.count(CheckRecord.id).desc())
        .limit(5)
        .all()
    )
    top_scam_types = [{"scam_type": st, "count": int(cnt)} for st, cnt in scam_rows]

    fb_total = db.query(func.count(FeedbackRecord.id)).scalar() or 0
    fb_accuracy = None
    if fb_total > 0:
        fb_correct = (
            db.query(func.count(FeedbackRecord.id))
            .filter(FeedbackRecord.is_correct.is_(True))
            .scalar()
            or 0
        )
        fb_accuracy = round((fb_correct / fb_total) * 100, 1)

    return StatsResponse(
        total_checks=total_checks,
        suspicious_count=suspicious_count,
        suspicious_pct=suspicious_pct,
        top_scam_types=top_scam_types,
        feedback_total=fb_total,
        feedback_accuracy=fb_accuracy,
    )

class ScanRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    source: str = Field(default="web", max_length=16)


_scan_cache: dict[str, dict] = {}


def _scan_reasons(features: dict, ml_score: float) -> list[str]:
    """Turn whatever the extractor found into short human-readable reasons."""
    reasons: list[str] = []
    if ml_score >= 0.8:
        reasons.append("Looks like known spam messages")
    for key, value in features.items():
        if key in ("rule_risk", "highlights") or not value:
            continue
        label = key.replace("_", " ").capitalize()
        if isinstance(value, (list, tuple, set)):
            items = [str(v) for v in list(value)[:2]]
            reasons.append(f"{label}: {', '.join(items)}")
        elif value is True:
            reasons.append(label)
    return reasons[:5]


@app.post("/api/scan")
def scan_message(payload: ScanRequest, request: Request):
    """Fast triage (rules + ML only, no LLM, no DB write) for the browser extension."""
    client_ip = request.client.host if request.client else "unknown"
    _check_rate_limit(client_ip, "scan")

    text_in = payload.message.strip()
    key = hashlib.sha256(text_in.encode("utf-8")).hexdigest()
    if key in _scan_cache:
        return _scan_cache[key]

    start = time.perf_counter()
    features = extract_features(text_in)
    rule_risk = float(features.get("rule_risk", 0.0) or 0.0)
    ml_score = float(predict_spam_probability(text_in))

    # Rules can rescue messages the English-trained ML model misses (e.g. Roman Urdu)
    risk = round(max(0.6 * ml_score + 0.4 * rule_risk, rule_risk), 3)
    level = "high" if risk >= 0.65 else "medium" if risk >= 0.35 else "low"

    result = {
        "risk": risk,
        "level": level,
        "ml_score": round(ml_score, 3),
        "rule_risk": round(rule_risk, 3),
        "reasons": _scan_reasons(features, ml_score),
        "ms": round((time.perf_counter() - start) * 1000, 1),
    }
    if len(_scan_cache) > 2000:
        _scan_cache.clear()
    _scan_cache[key] = result
    return result

@app.get("/api/check/{check_id}", response_model=CheckResponse)
def get_check(check_id: int, db: Session = Depends(get_db)):
    """Return one saved check (used when opening an item from the feed or history)."""
    r = db.query(CheckRecord).filter(CheckRecord.id == check_id).first()
    if not r:
        raise HTTPException(status_code=404, detail=f"Check id {check_id} not found.")
    return CheckResponse(
        check_id=r.id, message=r.message, label=r.label, confidence=r.confidence,
        ml_score=r.ml_score, rule_risk=r.rule_risk, scam_type=r.scam_type,
        red_flags=r.red_flags, summary=r.summary, advice=r.advice, path=r.path,
        mode=r.mode, highlights=[], trace=r.trace, latency_ms=r.latency_ms,
        created_at=r.created_at,
    )

@app.get("/api/feed")
def get_feed(limit: int = Query(default=20, ge=1, le=100), db: Session = Depends(get_db)):
    """Latest checks for the dashboard Live Feed (polled every few seconds)."""
    rows = db.query(CheckRecord).order_by(CheckRecord.id.desc()).limit(limit).all()
    return [
        {
            "id": r.id,
            "message": (r.message or "")[:200],
            "label": r.label,
            "confidence": r.confidence,
            "scam_type": r.scam_type,
            "path": r.path,
            "mode": r.mode,
            "source": getattr(r, "source", None) or "web",
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in rows
    ]

@app.get("/api/graph", response_class=PlainTextResponse)
def get_graph_mermaid():
    """Return Mermaid architecture diagram of the LangGraph pipeline."""
    return PlainTextResponse(get_mermaid_diagram(), media_type="text/plain")


@app.get("/api/metrics")
def get_metrics():
    """Return ML training metrics and optional pipeline evaluation results."""
    ml_metrics = (
        json.loads(ML_METRICS_PATH.read_text(encoding="utf-8"))
        if ML_METRICS_PATH.exists()
        else None
    )
    eval_results = (
        json.loads(EVAL_RESULTS_PATH.read_text(encoding="utf-8"))
        if EVAL_RESULTS_PATH.exists()
        else None
    )
    return {"ml": ml_metrics, "eval": eval_results}
