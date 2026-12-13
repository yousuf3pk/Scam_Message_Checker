"""SQLAlchemy database configuration, models, and startup retry logic."""

from __future__ import annotations

import logging
import os
import time
from datetime import datetime, timezone
from typing import Generator

from sqlalchemy import Boolean, Column, DateTime, Float, ForeignKey, Integer, JSON, String, Text, create_engine, text
from sqlalchemy.orm import Session, declarative_base, sessionmaker

logger = logging.getLogger(__name__)


def normalize_database_url(raw_url: str | None) -> str:
    """Normalize DATABASE_URL for SQLAlchemy + psycopg2, defaulting to local SQLite."""
    if not raw_url or not raw_url.strip():
        return "sqlite:///./local.db"
    url = raw_url.strip()
    if url.startswith("postgres://"):
        return "postgresql+psycopg2://" + url[len("postgres://") :]
    if url.startswith("postgresql://"):
        return "postgresql+psycopg2://" + url[len("postgresql://") :]
    return url


DATABASE_URL = normalize_database_url(os.getenv("DATABASE_URL"))
IS_SQLITE = DATABASE_URL.startswith("sqlite")

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False} if IS_SQLITE else {},
    pool_pre_ping=True,
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class CheckRecord(Base):
    """Persisted scam check result and agent trace."""

    __tablename__ = "checks"

    id = Column(Integer, primary_key=True, index=True)
    message = Column(Text, nullable=False)
    label = Column(String(20), nullable=False)
    confidence = Column(Integer, nullable=False)
    ml_score = Column(Float, nullable=False)
    rule_risk = Column(Float, nullable=False)
    scam_type = Column(String(64), nullable=False)
    red_flags = Column(JSON, nullable=False, default=list)
    summary = Column(Text, nullable=False)
    advice = Column(Text, nullable=False)
    path = Column(String(16), nullable=False)
    mode = Column(String(16), nullable=False)
    trace = Column(JSON, nullable=False, default=list)
    latency_ms = Column(Float, nullable=False)
    source = Column(String(16), nullable=False, default="web", server_default="web")
    created_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))


class FeedbackRecord(Base):
    """User accuracy feedback linked to a check."""

    __tablename__ = "feedback"

    id = Column(Integer, primary_key=True, index=True)
    check_id = Column(Integer, ForeignKey("checks.id", ondelete="CASCADE"), nullable=False, index=True)
    is_correct = Column(Boolean, nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))


def init_db(max_wait_seconds: float = 30.0) -> None:
    """Wait up to ~30s for database readiness and create tables."""
    deadline = time.monotonic() + max_wait_seconds
    attempt = 0
    while True:
        attempt += 1
        try:
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            Base.metadata.create_all(bind=engine)
            logger.info("Database ready and tables initialized (%s).", "SQLite" if IS_SQLITE else "PostgreSQL")
            return
        except Exception as exc:  # noqa: BLE001
            if time.monotonic() >= deadline:
                logger.error("Database connection failed after %.1fs: %s", max_wait_seconds, exc)
                raise
            wait_s = min(2.0, max(0.5, deadline - time.monotonic()))
            logger.warning("DB not ready (attempt %d): %s; retrying in %.1fs...", attempt, exc, wait_s)
            time.sleep(wait_s)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a DB session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
