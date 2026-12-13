"""Evaluate ML-only vs the full multi-agent pipeline on held-out messages."""

from __future__ import annotations

import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score

load_dotenv()

from app.agents.ml_classifier import predict_spam_probability  # noqa: E402
from app.graph import run_scam_check  # noqa: E402

EVAL_DIR = Path(__file__).resolve().parent
TEST_MESSAGES_PATH = EVAL_DIR / "test_messages.json"
RESULTS_PATH = EVAL_DIR / "results.json"


def _compute_metrics(y_true: list[int], y_pred: list[int]) -> dict[str, float]:
    return {
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "precision": round(float(precision_score(y_true, y_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, y_pred, zero_division=0)), 4),
        "f1": round(float(f1_score(y_true, y_pred, zero_division=0)), 4),
    }


def run_evaluation(sleep_seconds: float = 1.5) -> dict:
    """Run ML-only and full pipeline over test_messages.json and save results.json."""
    items = json.loads(TEST_MESSAGES_PATH.read_text(encoding="utf-8"))
    has_groq = bool(os.getenv("GROQ_API_KEY", "").strip())

    y_true: list[int] = []
    y_ml: list[int] = []
    y_pipeline: list[int] = []
    modes: dict[str, int] = {"live": 0, "degraded": 0, "cached": 0}
    paths: dict[str, int] = {"fast": 0, "deep": 0}
    per_item: list[dict] = []

    for idx, item in enumerate(items, start=1):
        msg = item["message"]
        expected_int = 1 if item["label"] == "SUSPICIOUS" else 0
        y_true.append(expected_int)

        ml_prob = predict_spam_probability(msg)
        ml_pred = 1 if ml_prob >= 0.5 else 0
        y_ml.append(ml_pred)

        res = run_scam_check(msg, use_cache=False)
        pipe_pred = 1 if res["label"] == "SUSPICIOUS" else 0
        y_pipeline.append(pipe_pred)

        modes[res["mode"]] = modes.get(res["mode"], 0) + 1
        paths[res["path"]] = paths.get(res["path"], 0) + 1

        per_item.append(
            {
                "id": item["id"],
                "expected": item["label"],
                "ml_prob": ml_prob,
                "ml_label": "SUSPICIOUS" if ml_pred else "SAFE",
                "pipeline_label": res["label"],
                "path": res["path"],
                "mode": res["mode"],
                "language": item.get("language", "unknown"),
            }
        )
        print(
            f"[{idx:02d}/{len(items)}] exp={item['label']:10s} | ml={ml_prob:.2f} "
            f"| pipe={res['label']:10s} ({res['path']}/{res['mode']})"
        )

        if has_groq and res["path"] == "deep" and idx < len(items):
            time.sleep(sleep_seconds)

    results = {
        "total_messages": len(items),
        "ml_only": _compute_metrics(y_true, y_ml),
        "full_pipeline": _compute_metrics(y_true, y_pipeline),
        "paths": paths,
        "modes": modes,
        "groq_configured": has_groq,
        "evaluated_at": datetime.now(timezone.utc).isoformat(),
        "details": per_item,
    }
    RESULTS_PATH.write_text(json.dumps(results, indent=2), encoding="utf-8")

    print("\n=== Evaluation Summary ===")
    print("ML-only      :", results["ml_only"])
    print("Full pipeline:", results["full_pipeline"])
    print(f"Saved results to {RESULTS_PATH}")
    return results


if __name__ == "__main__":
    run_evaluation()
