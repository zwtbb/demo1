from __future__ import annotations

import argparse
import json

import duckdb
import pandas as pd

from common import MART_DIR, db_path, load_config


def diff_row(metric: str, a_value: float, b_value: float) -> dict:
    return {
        "metric": metric,
        "group_a_value": a_value,
        "group_b_value": b_value,
        "absolute_diff": b_value - a_value,
        "relative_uplift": (b_value - a_value) / a_value if a_value else None,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Build v2 marts and A/B summaries.")
    parser.add_argument("--config", default=None)
    args = parser.parse_args()
    config = load_config(args.config)
    con = duckdb.connect(str(db_path(config)))

    overview = con.execute(
        """
        SELECT
            COUNT(DISTINCT session_id) AS sessions,
            COUNT(DISTINCT query_id) AS queries,
            COUNT(DISTINCT query_id) * 1.0 / NULLIF(COUNT(DISTINCT session_id), 0) AS avg_queries_per_session
        FROM fact_query
        """
    ).fetchdf()
    coverage = con.execute(
        """
        SELECT dataset_source, task_type, domain, COUNT(*) AS sample_count
        FROM dim_dataset_sample
        GROUP BY 1, 2, 3
        ORDER BY sample_count DESC
        """
    ).fetchdf()
    retrieval = con.execute(
        """
        SELECT
            experiment_group,
            COUNT(*) AS query_count,
            AVG(CASE WHEN hit_at_1 THEN 1.0 ELSE 0.0 END) AS hit_at_1,
            AVG(CASE WHEN hit_at_3 THEN 1.0 ELSE 0.0 END) AS hit_at_3,
            AVG(mrr) AS mrr,
            AVG(context_precision) AS context_precision,
            AVG(context_recall) AS context_recall,
            AVG(retrieval_latency_ms) AS avg_retrieval_latency_ms,
            quantile_cont(retrieval_latency_ms, 0.9) AS p90_retrieval_latency_ms
        FROM fact_retrieval
        GROUP BY 1
        ORDER BY 1
        """
    ).fetchdf()
    generation = con.execute(
        """
        SELECT
            experiment_group,
            COUNT(*) AS query_count,
            AVG(CASE WHEN refusal_flag THEN 1.0 ELSE 0.0 END) AS refusal_rate,
            AVG(generation_latency_ms) AS avg_generation_latency_ms,
            quantile_cont(generation_latency_ms, 0.9) AS p90_generation_latency_ms
        FROM fact_generation
        GROUP BY 1
        ORDER BY 1
        """
    ).fetchdf()
    evaluation = con.execute(
        """
        SELECT
            experiment_group,
            COUNT(*) AS query_count,
            AVG(response_relevancy) AS response_relevancy,
            AVG(faithfulness) AS faithfulness,
            AVG(groundedness) AS groundedness,
            AVG(CASE WHEN hallucination_flag THEN 1.0 ELSE 0.0 END) AS hallucination_rate,
            AVG(quality) AS avg_quality
        FROM fact_evaluation
        GROUP BY 1
        ORDER BY 1
        """
    ).fetchdf()
    badcase = con.execute(
        """
        SELECT
            experiment_group,
            COUNT(*) AS badcase_count
        FROM fact_badcase
        GROUP BY 1
        ORDER BY 1
        """
    ).fetchdf()

    def group_value(frame: pd.DataFrame, group: str, column: str) -> float:
        return float(frame.loc[frame["experiment_group"] == group, column].iloc[0])

    ab_retrieval = pd.DataFrame(
        [
            diff_row(metric, group_value(retrieval, "A", metric), group_value(retrieval, "B", metric))
            for metric in ["hit_at_3", "mrr", "context_recall", "avg_retrieval_latency_ms"]
        ]
    )
    ab_generation = pd.DataFrame(
        [
            diff_row(metric, group_value(generation, "A", metric), group_value(generation, "B", metric))
            for metric in ["refusal_rate", "avg_generation_latency_ms"]
        ]
    )
    ab_eval = pd.DataFrame(
        [
            diff_row(metric, group_value(evaluation, "A", metric), group_value(evaluation, "B", metric))
            for metric in ["faithfulness", "groundedness", "hallucination_rate"]
        ]
    )
    total_by_group = con.execute(
        "SELECT experiment_group, COUNT(*) AS total_count FROM fact_query GROUP BY 1 ORDER BY 1"
    ).fetchdf()
    bad_rate_a = group_value(badcase, "A", "badcase_count") / group_value(total_by_group, "A", "total_count")
    bad_rate_b = group_value(badcase, "B", "badcase_count") / group_value(total_by_group, "B", "total_count")
    ab_guardrail = pd.DataFrame(
        [
            diff_row("bad_case_rate", bad_rate_a, bad_rate_b),
            diff_row(
                "p90_retrieval_latency_ms",
                group_value(retrieval, "A", "p90_retrieval_latency_ms"),
                group_value(retrieval, "B", "p90_retrieval_latency_ms"),
            ),
        ]
    )
    summary = {
        "project": "AI Product Analytics & RAG Evaluation Workbench",
        "randomization_unit": "sample_id",
        "dureader_samples": int(coverage.loc[coverage["dataset_source"] == "dureader", "sample_count"].sum()),
        "ragtruth_samples": int(coverage.loc[coverage["dataset_source"] == "ragtruth", "sample_count"].sum()),
        "retrieval_primary": ab_retrieval.to_dict(orient="records"),
        "eval_primary": ab_eval.to_dict(orient="records"),
    }

    outputs = {
        "overview_metrics.csv": overview,
        "dataset_coverage.csv": coverage,
        "retrieval_metrics.csv": retrieval,
        "generation_metrics.csv": generation,
        "evaluation_metrics.csv": evaluation,
        "ab_retrieval_metrics.csv": ab_retrieval,
        "ab_generation_metrics.csv": ab_generation,
        "ab_eval_metrics.csv": ab_eval,
        "ab_guardrail_metrics.csv": ab_guardrail,
    }
    for filename, frame in outputs.items():
        frame.to_csv(MART_DIR / filename, index=False, encoding="utf-8")
    (MART_DIR / "ab_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    con.close()
    print("Built v2 metrics and A/B marts.")


if __name__ == "__main__":
    main()
