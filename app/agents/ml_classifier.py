"""ML classifier agent using the trained TF-IDF + LogisticRegression model."""

from __future__ import annotations

import time
from functools import lru_cache
from pathlib import Path
from typing import Any

import joblib

MODEL_PATH = Path(__file__).resolve().parent.parent / "ml" / "model.joblib"


@lru_cache(maxsize=1)
def load_model():
    """Load and cache the serialized scikit-learn pipeline."""
    if not MODEL_PATH.exists():
        raise FileNotFoundError(
            f"ML model not found at {MODEL_PATH}. Run `python -m app.ml.train` first."
        )
    return joblib.load(MODEL_PATH)


def predict_spam_probability(message: str) -> float:
    """Return spam probability in [0.0, 1.0] for a single message."""
    model = load_model()
    prob = float(model.predict_proba([message])[0][1])
    return round(min(max(prob, 0.0), 1.0), 4)


def ml_classifier_node(state: dict[str, Any]) -> dict[str, Any]:
    """LangGraph node: score message with the local ML model."""
    t0 = time.perf_counter()
    prob = predict_spam_probability(state["message"])
    ms = round((time.perf_counter() - t0) * 1000, 2)
    return {
        "ml_score": prob,
        "trace": [
            {
                "agent": "ml_classifier",
                "output": {"spam_probability": prob},
                "ms": ms,
            }
        ],
    }
