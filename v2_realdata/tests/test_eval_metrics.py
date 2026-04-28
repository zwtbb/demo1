from __future__ import annotations

from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[2]
MART = ROOT / "v2_realdata" / "data" / "mart"


def test_retrieval_and_eval_metrics() -> None:
    retrieval = pd.read_csv(MART / "retrieval_metrics.csv")
    evaluation = pd.read_csv(MART / "evaluation_metrics.csv")
    assert {"A", "B"} == set(retrieval["experiment_group"])
    assert {"hit_at_1", "hit_at_3", "mrr"}.issubset(retrieval.columns)
    assert retrieval["hit_at_3"].between(0, 1).all()
    assert evaluation["hallucination_rate"].between(0, 1).all()
    assert evaluation["hallucination_rate"].max() < 1.0
    assert evaluation["groundedness"].between(0, 1).all()
    assert evaluation["faithfulness"].nunique() == 1
    assert evaluation["groundedness"].nunique() == 1
