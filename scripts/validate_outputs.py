from __future__ import annotations

import argparse

import duckdb
import pandas as pd

from common import MART_DIR, ROOT, db_path, load_config


REQUIRED_TABLES = [
    "raw_events",
    "dim_dataset_sample",
    "dim_document",
    "dim_session",
    "fact_query",
    "fact_retrieval",
    "fact_generation",
    "fact_evaluation",
    "fact_feedback",
    "fact_experiment_assignment",
    "fact_badcase",
]

REQUIRED_MARTS = [
    "dataset_coverage.csv",
    "retrieval_metrics.csv",
    "evaluation_metrics.csv",
    "badcase_distribution.csv",
    "badcase_examples_detailed.csv",
    "ragtruth_label_audit_samples.csv",
    "eval_run_registry.csv",
    "ab_retrieval_metrics.csv",
    "ab_generation_metrics.csv",
    "ab_eval_metrics.csv",
    "ab_guardrail_metrics.csv",
    "ab_summary.json",
]

REQUIRED_ASSETS = [
    "v2_retrieval_ab.png",
    "v2_groundedness_eval.png",
    "v2_badcase_distribution.png",
    "v2_badcase_explorer.png",
]


def assert_true(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate v2 outputs.")
    parser.add_argument("--config", default=None)
    parser.add_argument("--require-optional-generation", action="store_true")
    args = parser.parse_args()
    config = load_config(args.config)
    con = duckdb.connect(str(db_path(config)))
    for table in REQUIRED_TABLES:
        count = con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        assert_true(count > 0, f"{table} must be non-empty")
    coverage = con.execute(
        """
        SELECT dataset_source, COUNT(*) AS n
        FROM dim_dataset_sample
        GROUP BY 1
        """
    ).fetchdf()
    con.close()
    counts = dict(zip(coverage["dataset_source"], coverage["n"], strict=True))
    assert_true(counts.get("dureader", 0) >= 1000, "DuReader sample count must be >= 1000")
    assert_true(counts.get("ragtruth", 0) >= 1000, "RAGTruth sample count must be >= 1000")
    for filename in REQUIRED_MARTS:
        path = MART_DIR / filename
        assert_true(path.exists() and path.stat().st_size > 0, f"Missing or empty mart: {filename}")
        if path.suffix == ".csv":
            assert_true(len(pd.read_csv(path)) > 0, f"Empty csv mart: {filename}")
    for filename in REQUIRED_ASSETS:
        path = ROOT / "docs" / "assets" / filename
        assert_true(path.exists() and path.stat().st_size > 0, f"Missing or empty asset: {filename}")
    retrieval = pd.read_csv(MART_DIR / "retrieval_metrics.csv")
    assert_true(set(retrieval["experiment_group"]) == {"A", "B"}, "Retrieval metrics require A and B groups")
    evaluation = pd.read_csv(MART_DIR / "evaluation_metrics.csv")
    assert_true(evaluation["hallucination_rate"].between(0, 1).all(), "hallucination_rate must be in [0, 1]")
    assert_true(evaluation["groundedness"].between(0, 1).all(), "groundedness must be in [0, 1]")
    audit = pd.read_csv(MART_DIR / "ragtruth_label_audit_samples.csv")
    assert_true(len(audit) >= 30, "RAGTruth label audit requires at least 30 samples")
    assert_true(
        {"raw_hallucination_label", "parsed_hallucination_flag", "parsed_hallucination_type", "debug_reason"}.issubset(audit.columns),
        "RAGTruth label audit missing required fields",
    )
    detailed = pd.read_csv(MART_DIR / "badcase_examples_detailed.csv")
    assert_true(
        {
            "sample_id",
            "query",
            "retrieved_context",
            "reference_context",
            "output",
            "badcase_tag",
            "evaluator_score",
            "hallucination_label",
            "latency_ms",
            "dataset_source",
            "experiment_group",
        }.issubset(detailed.columns),
        "Detailed badcase examples missing required fields",
    )
    registry = pd.read_csv(MART_DIR / "eval_run_registry.csv")
    assert_true({"run_id", "experiment_group", "hit_at_3", "mrr", "hallucination_rate"}.issubset(registry.columns), "Run registry missing required fields")
    if args.require_optional_generation:
        for filename in ["generation_samples.csv", "llm_eval_metrics.csv"]:
            path = MART_DIR / filename
            assert_true(path.exists() and path.stat().st_size > 0, f"Missing optional generation output: {filename}")
            assert_true(len(pd.read_csv(path)) > 0, f"Empty optional generation output: {filename}")
        for filename in ["optional_generation_events.csv", "optional_generation_fact.csv"]:
            path = MART_DIR / filename
            assert_true(path.exists() and path.stat().st_size > 0, f"Missing optional generation mart: {filename}")
            assert_true(len(pd.read_csv(path)) > 0, f"Empty optional generation mart: {filename}")
        con = duckdb.connect(str(db_path(config)))
        optional_event_count = con.execute(
            """
            SELECT COUNT(*)
            FROM raw_events
            WHERE event_id LIKE 'optgen_%'
              AND event_type IN ('answer_returned', 'evaluator_done')
            """
        ).fetchone()[0]
        optional_fact_count = con.execute("SELECT COUNT(*) FROM fact_optional_generation").fetchone()[0]
        con.close()
        assert_true(optional_event_count > 0, "optional generation events must be written to raw_events")
        assert_true(optional_fact_count > 0, "fact_optional_generation must be non-empty")
    print("v2 validation passed.")


if __name__ == "__main__":
    main()
