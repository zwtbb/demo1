from __future__ import annotations

from pathlib import Path

import duckdb
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
MART_DIR = ROOT / "data" / "mart"
DB_PATH = MART_DIR / "ai_qna.duckdb"

REQUIRED_MART_FILES = [
    "overall_metrics.csv",
    "intent_metrics.csv",
    "channel_metrics.csv",
    "experiment_metrics.csv",
    "badcase_distribution.csv",
    "ab_query_metrics.csv",
    "ab_user_metrics.csv",
    "ab_guardrail_metrics.csv",
    "ab_summary.json",
    "badcase_examples.csv",
]

RATE_COLUMNS = [
    "solved_rate",
    "feedback_rate",
    "satisfaction_rate",
    "reask_rate",
    "retrieval_hit_rate",
    "answer_success_rate",
    "refusal_rate",
    "bad_case_rate",
]


def assert_true(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def validate_duckdb() -> None:
    assert_true(DB_PATH.exists(), f"Missing DuckDB database: {DB_PATH}")
    con = duckdb.connect(str(DB_PATH))
    fact_query_count = con.execute("SELECT COUNT(*) FROM fact_query").fetchone()[0]
    unique_query_count = con.execute("SELECT COUNT(DISTINCT query_id) FROM fact_query").fetchone()[0]
    null_keys = con.execute(
        """
        SELECT
            SUM(CASE WHEN query_id IS NULL THEN 1 ELSE 0 END) AS null_query_id,
            SUM(CASE WHEN user_id IS NULL THEN 1 ELSE 0 END) AS null_user_id
        FROM fact_query
        """
    ).fetchone()
    join_counts = con.execute(
        """
        SELECT
            COUNT(*) AS joined_count
        FROM fact_query q
        JOIN fact_retrieval r USING (query_id)
        JOIN fact_answer a USING (query_id)
        JOIN fact_feedback f USING (query_id)
        JOIN fact_experiment_assignment e ON q.user_id = e.user_id
        """
    ).fetchone()[0]
    con.close()

    assert_true(fact_query_count > 0, "fact_query row count must be > 0")
    assert_true(unique_query_count == fact_query_count, "fact_query.query_id must be unique")
    assert_true(null_keys[0] == 0 and null_keys[1] == 0, "fact_query query_id/user_id cannot be null")
    assert_true(join_counts == fact_query_count, "Core fact table join coverage must equal fact_query row count")


def validate_mart_files() -> None:
    for filename in REQUIRED_MART_FILES:
        path = MART_DIR / filename
        assert_true(path.exists(), f"Missing mart output: {path}")
        assert_true(path.stat().st_size > 0, f"Mart output is empty: {path}")


def validate_metric_ranges() -> None:
    for filename in ["overall_metrics.csv", "intent_metrics.csv", "channel_metrics.csv", "experiment_metrics.csv"]:
        frame = pd.read_csv(MART_DIR / filename)
        assert_true(len(frame) > 0, f"{filename} must have at least one row")
        for column in RATE_COLUMNS:
            if column in frame.columns:
                valid = frame[column].dropna().between(0, 1).all()
                assert_true(bool(valid), f"{filename}.{column} must be within [0, 1]")

    for filename in ["ab_query_metrics.csv", "ab_user_metrics.csv", "ab_guardrail_metrics.csv"]:
        frame = pd.read_csv(MART_DIR / filename)
        assert_true(len(frame) > 0, f"{filename} must have at least one row")
        for column in ["group_a_value", "group_b_value"]:
            if column in frame.columns:
                rates = frame.loc[frame["metric"].str.contains("rate"), column].dropna()
                assert_true(bool(rates.between(0, 1).all()), f"{filename}.{column} rate rows must be within [0, 1]")


def main() -> None:
    validate_duckdb()
    validate_mart_files()
    validate_metric_ranges()
    print("Validation passed.")


if __name__ == "__main__":
    main()
