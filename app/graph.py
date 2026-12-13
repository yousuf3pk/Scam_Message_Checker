"""LangGraph multi-agent orchestration with SHA-256 caching and Mermaid export."""

from __future__ import annotations

import hashlib
import operator
import time
from typing import Annotated, Any, Literal, TypedDict

from langgraph.graph import END, START, StateGraph

from app.agents.extractor import extractor_node
from app.agents.llm_analyst import llm_analyst_node
from app.agents.ml_classifier import ml_classifier_node
from app.agents.verdict import verdict_node


class ScamCheckState(TypedDict, total=False):
    """Shared state passed across LangGraph nodes."""

    message: str
    features: dict[str, Any]
    ml_score: float
    llm_analysis: dict[str, Any] | None
    verdict: dict[str, Any]
    trace: Annotated[list[dict[str, Any]], operator.add]
    path: Literal["fast", "deep"]


def router_node(state: ScamCheckState) -> dict[str, Any]:
    """Decide FAST vs DEEP path after extractor and ml_classifier finish in parallel."""
    t0 = time.perf_counter()
    ml_score = float(state.get("ml_score", 0.0))
    features = state.get("features", {})
    rule_risk = float(features.get("rule_risk", 0.0))
    has_injection = bool(features.get("prompt_injection_signals"))

    # Fast path only when ML & rules strongly agree (and no prompt injection / disclaimer ambiguity)
    both_high = ml_score >= 0.80 and rule_risk >= 0.55
    both_low = ml_score <= 0.20 and rule_risk <= 0.15 and not has_injection
    path: Literal["fast", "deep"] = "fast" if (both_high or both_low) else "deep"

    ms = round((time.perf_counter() - t0) * 1000, 2)
    return {
        "path": path,
        "trace": [
            {
                "agent": "router",
                "output": {
                    "path": path,
                    "ml_score": ml_score,
                    "rule_risk": rule_risk,
                    "reason": "ML and rules strongly agree" if path == "fast" else "Uncertain or signals disagree; running LLM analyst",
                },
                "ms": ms,
            }
        ],
    }


def _route_after_router(state: ScamCheckState) -> str:
    return "verdict" if state.get("path") == "fast" else "llm_analyst"


def build_graph():
    """Compile the parallel-entry + conditional-routing LangGraph workflow."""
    builder = StateGraph(ScamCheckState)
    builder.add_node("extractor", extractor_node)
    builder.add_node("ml_classifier", ml_classifier_node)
    builder.add_node("router", router_node)
    builder.add_node("llm_analyst", llm_analyst_node)
    builder.add_node("verdict", verdict_node)

    # Parallel start: extractor and ml_classifier run concurrently, then join at router
    builder.add_edge(START, "extractor")
    builder.add_edge(START, "ml_classifier")
    builder.add_edge(["extractor", "ml_classifier"], "router")

    builder.add_conditional_edges(
        "router",
        _route_after_router,
        {"verdict": "verdict", "llm_analyst": "llm_analyst"},
    )
    builder.add_edge("llm_analyst", "verdict")
    builder.add_edge("verdict", END)

    return builder.compile()


graph = build_graph()

# In-memory SHA-256 response cache so repeated demo checks are instant and quota-free
_RESULT_CACHE: dict[str, dict[str, Any]] = {}


def get_mermaid_diagram() -> str:
    """Return Mermaid architecture diagram generated directly from the compiled graph."""
    return graph.get_graph().draw_mermaid()


def run_scam_check(message: str, use_cache: bool = True) -> dict[str, Any]:
    """Execute the multi-agent graph (with optional SHA-256 caching) and return normalized result."""
    msg_hash = hashlib.sha256(message.strip().encode("utf-8")).hexdigest()
    t0 = time.perf_counter()

    if use_cache and msg_hash in _RESULT_CACHE:
        cached = dict(_RESULT_CACHE[msg_hash])
        cached["mode"] = "cached"
        cached["latency_ms"] = round((time.perf_counter() - t0) * 1000, 2)
        return cached

    final_state = graph.invoke({"message": message, "trace": []})
    total_ms = round((time.perf_counter() - t0) * 1000, 2)

    features = final_state.get("features", {})
    verdict = final_state.get("verdict", {})
    result = {
        "label": verdict.get("label", "SUSPICIOUS"),
        "confidence": int(verdict.get("confidence", 50)),
        "ml_score": float(final_state.get("ml_score", 0.0)),
        "rule_risk": float(features.get("rule_risk", 0.0)),
        "scam_type": verdict.get("scam_type", "unknown"),
        "red_flags": verdict.get("red_flags", []),
        "summary": verdict.get("summary", ""),
        "advice": verdict.get("advice", ""),
        "path": final_state.get("path", "deep"),
        "mode": verdict.get("mode", "degraded"),
        "highlights": features.get("highlights", []),
        "trace": final_state.get("trace", []),
        "latency_ms": total_ms,
    }

    if use_cache:
        _RESULT_CACHE[msg_hash] = dict(result)
    return result
