from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG_PATH = ROOT / "config.yaml"

DEFAULT_CONFIG: dict[str, Any] = {
    "random_seed": 42,
    "query_count": 30_000,
    "user_count": 5_000,
    "experiment_name": "rag_strategy_v1",
    "retrieval_miss_top1_threshold": 0.35,
    "low_relevance_top3_threshold": 0.45,
    "high_latency_threshold_ms": 2500,
    "high_risk_intents": ["账号登录"],
    "badcase_priority_order": [
        "retrieval_miss",
        "low_relevance",
        "incomplete_answer",
        "high_latency",
        "improper_refusal",
        "hallucination_risk",
    ],
    "guardrail_latency_lift_threshold": 0.10,
    "guardrail_badcase_delta_threshold": 0.02,
    "badcase_examples_per_class": 20,
    "bootstrap_iterations": 1000,
}


def load_config(path: str | Path | None = None) -> dict[str, Any]:
    config_path = Path(path) if path else DEFAULT_CONFIG_PATH
    config = DEFAULT_CONFIG.copy()
    if config_path.exists():
        loaded = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}
        config.update(loaded)
    return config
