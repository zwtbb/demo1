from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
MART_DIR = ROOT / "data" / "mart"


def test_core_mart_files_exist_and_are_nonempty() -> None:
    required = [
        "overall_metrics.csv",
        "intent_metrics.csv",
        "channel_metrics.csv",
        "experiment_metrics.csv",
        "badcase_distribution.csv",
        "ab_query_metrics.csv",
        "ab_user_metrics.csv",
        "ab_guardrail_metrics.csv",
        "badcase_examples.csv",
    ]
    for filename in required:
        path = MART_DIR / filename
        assert path.exists(), filename
        assert path.stat().st_size > 0, filename


def test_key_fields_and_row_lower_bounds() -> None:
    overall = pd.read_csv(MART_DIR / "overall_metrics.csv")
    assert {"query_count", "solved_rate", "feedback_rate", "bad_case_rate"}.issubset(overall.columns)
    assert int(overall.loc[0, "query_count"]) >= 30_000

    ab_query = pd.read_csv(MART_DIR / "ab_query_metrics.csv")
    assert {"metric", "group_a_value", "group_b_value", "absolute_diff", "p_value", "ci95_low", "ci95_high"}.issubset(
        ab_query.columns
    )
    assert {"solved_rate", "feedback_rate"}.issubset(set(ab_query["metric"]))

    examples = pd.read_csv(MART_DIR / "badcase_examples.csv")
    assert {"query_id", "intent", "channel", "group_name", "final_badcase_tag"}.issubset(examples.columns)
    assert len(examples) >= 20


def test_validation_script_passes() -> None:
    completed = subprocess.run([sys.executable, "scripts/validate_outputs.py"], cwd=ROOT)
    assert completed.returncode == 0
