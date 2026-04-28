from __future__ import annotations

from pathlib import Path

import duckdb
import pandas as pd


ROOT = Path(__file__).resolve().parents[2]
V2 = ROOT / "v2_realdata"
MART = V2 / "data" / "mart"
DB = MART / "rag_eval_workbench.duckdb"


def test_core_tables_and_marts() -> None:
    con = duckdb.connect(str(DB))
    for table in ["dim_dataset_sample", "fact_query", "fact_retrieval", "fact_evaluation", "fact_badcase"]:
        assert con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] > 0
    con.close()
    for filename in [
        "ab_retrieval_metrics.csv",
        "ab_eval_metrics.csv",
        "ab_guardrail_metrics.csv",
        "badcase_distribution.csv",
        "badcase_examples_detailed.csv",
        "ragtruth_label_audit_samples.csv",
        "eval_run_registry.csv",
    ]:
        path = MART / filename
        assert path.exists()
        assert len(pd.read_csv(path)) > 0


def test_v2_enrichment_fields() -> None:
    detailed = pd.read_csv(MART / "badcase_examples_detailed.csv")
    assert {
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
    }.issubset(detailed.columns)
    registry = pd.read_csv(MART / "eval_run_registry.csv")
    assert {
        "run_id",
        "run_time",
        "dataset_version",
        "sample_limit",
        "retriever_type",
        "top_k",
        "reranker_enabled",
        "prompt_policy",
        "evaluator_version",
        "seed",
        "hit_at_3",
        "mrr",
        "hallucination_rate",
        "bad_case_rate",
        "avg_latency_ms",
    }.issubset(registry.columns)
    latest_run_id = registry.iloc[-1]["run_id"]
    latest = registry[registry["run_id"] == latest_run_id].copy()
    retrieval = pd.read_csv(MART / "retrieval_metrics.csv")
    generation = pd.read_csv(MART / "generation_metrics.csv")
    for _, row in latest.iterrows():
        group = row["experiment_group"]
        retrieval_latency = float(retrieval.loc[retrieval["experiment_group"] == group, "avg_retrieval_latency_ms"].iloc[0])
        generation_latency = float(generation.loc[generation["experiment_group"] == group, "avg_generation_latency_ms"].iloc[0])
        assert abs(float(row["avg_latency_ms"]) - (retrieval_latency + generation_latency)) < 1e-9
