"""Pydantic schemas for API requests/responses and structured LLM outputs."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator


class LLMAnalysisOutput(BaseModel):
    """Structured output returned by the LLM Analyst agent."""

    red_flags: list[str] = Field(default_factory=list)
    scam_type: str = Field(default="unknown")
    reasoning: str = Field(default="")
    language: str = Field(default="English")


class VerdictLLMOutput(BaseModel):
    """Structured output returned by the Verdict agent."""

    label: Literal["SAFE", "SUSPICIOUS"]
    confidence: int = Field(ge=0, le=100)
    summary: str
    red_flags: list[str] = Field(default_factory=list)
    advice: str


class CheckRequest(BaseModel):
    """POST /api/check payload."""

    message: str = Field(..., min_length=1, max_length=2000)

    @field_validator("message")
    @classmethod
    def must_not_be_blank(cls, v: str) -> str:
        stripped = v.strip()
        if not stripped:
            raise ValueError("Message cannot be empty or whitespace only.")
        return stripped


class TraceEntry(BaseModel):
    """Single agent execution step."""

    agent: str
    output: dict[str, Any]
    ms: float


class CheckResponse(BaseModel):
    """POST /api/check response."""

    check_id: int
    message: str
    label: Literal["SAFE", "SUSPICIOUS"]
    confidence: int
    ml_score: float
    rule_risk: float
    scam_type: str
    red_flags: list[str]
    summary: str
    advice: str
    path: Literal["fast", "deep"]
    mode: Literal["live", "degraded", "cached"]
    highlights: list[str] = Field(default_factory=list)
    trace: list[TraceEntry]
    latency_ms: float
    created_at: datetime


class FeedbackRequest(BaseModel):
    """POST /api/feedback payload."""

    check_id: int = Field(..., ge=1)
    is_correct: bool


class FeedbackResponse(BaseModel):
    """POST /api/feedback response."""

    id: int
    check_id: int
    is_correct: bool
    created_at: datetime


class HistoryItem(BaseModel):
    """Compact check entry for history display."""

    id: int
    message: str
    label: str
    confidence: int
    scam_type: str
    path: str
    mode: str
    latency_ms: float
    created_at: datetime


class StatsResponse(BaseModel):
    """Aggregate usage and feedback accuracy metrics."""

    total_checks: int
    suspicious_count: int
    suspicious_pct: float
    top_scam_types: list[dict[str, Any]]
    feedback_total: int
    feedback_accuracy: float | None
