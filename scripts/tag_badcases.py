from __future__ import annotations

import argparse

import duckdb
import pandas as pd

from common import MART_DIR, db_path, load_config


def first_tag(row: pd.Series, config: dict) -> tuple[str | None, str]:
    thresholds = config["thresholds"]
    retrieval_latency = 0 if pd.isna(row.get("retrieval_latency_ms")) else row.get("retrieval_latency_ms")
    generation_latency = 0 if pd.isna(row.get("generation_latency_ms")) else row.get("generation_latency_ms")
    hit_at_3 = False if pd.isna(row.get("hit_at_3")) else bool(row.get("hit_at_3"))
    context_recall = 1.0 if pd.isna(row.get("context_recall")) else float(row.get("context_recall"))
    response_relevancy = 1.0 if pd.isna(row.get("response_relevancy")) else float(row.get("response_relevancy"))
    refusal_flag = False if pd.isna(row.get("refusal_flag")) else bool(row.get("refusal_flag"))
    hallucination_type = "" if pd.isna(row.get("hallucination_type")) else row.get("hallucination_type")
    checks = {
        "retrieval_miss": (hit_at_3 is False, "positive document missing from top3"),
        "low_context_recall": (context_recall < thresholds["low_context_recall"], "context recall below threshold"),
        "hallucination_conflict": (hallucination_type == "conflict", "RAGTruth conflict label"),
        "baseless_information": (hallucination_type == "baseless", "RAGTruth baseless information label"),
        "low_relevance": (response_relevancy < thresholds["low_relevance_score"], "low response relevancy proxy"),
        "high_latency": (
            max(retrieval_latency, generation_latency) > thresholds["high_latency_ms"],
            "latency above threshold",
        ),
        "refusal_or_no_answer": (refusal_flag, "empty or refusal-like answer"),
    }
    for label in config["badcase_priority_order"]:
        matched, reason = checks[label]
        if matched:
            return label, reason
    return None, ""


def main() -> None:
    parser = argparse.ArgumentParser(description="Tag v2 mutually exclusive bad cases.")
    parser.add_argument("--config", default=None)
    args = parser.parse_args()
    config = load_config(args.config)
    con = duckdb.connect(str(db_path(config)))
    frame = con.execute(
        """
        SELECT
            q.query_id,
            q.sample_id,
            q.dataset_source,
            q.experiment_group,
            r.hit_at_3,
            r.context_recall,
            r.retrieval_latency_ms,
            g.generation_latency_ms,
            g.refusal_flag,
            e.response_relevancy,
            e.hallucination_type
        FROM fact_query q
        LEFT JOIN fact_retrieval r
            ON q.query_id = r.query_id AND q.experiment_group = r.experiment_group
        LEFT JOIN fact_generation g
            ON q.query_id = g.query_id AND q.experiment_group = g.experiment_group
        LEFT JOIN fact_evaluation e
            ON q.query_id = e.query_id AND q.experiment_group = e.experiment_group
        """
    ).fetchdf()
    tags = frame.apply(lambda row: first_tag(row, config), axis=1)
    frame["final_badcase_tag"] = [item[0] for item in tags]
    frame["reason"] = [item[1] for item in tags]
    badcases = frame.loc[frame["final_badcase_tag"].notna(), [
        "query_id",
        "sample_id",
        "dataset_source",
        "experiment_group",
        "final_badcase_tag",
        "reason",
    ]]
    con.execute("DELETE FROM fact_badcase")
    con.register("badcases_frame", badcases)
    con.execute("INSERT INTO fact_badcase SELECT * FROM badcases_frame")
    con.unregister("badcases_frame")
    dist = con.execute(
        """
        SELECT dataset_source, experiment_group, final_badcase_tag AS badcase_tag, COUNT(*) AS sample_count
        FROM fact_badcase
        GROUP BY 1, 2, 3
        ORDER BY sample_count DESC
        """
    ).fetchdf()
    examples = con.execute(
        """
        SELECT b.*, q.query_text
        FROM fact_badcase b
        JOIN fact_query q USING (query_id)
        QUALIFY ROW_NUMBER() OVER (PARTITION BY final_badcase_tag ORDER BY b.sample_id) <= 20
        """
    ).fetchdf()
    detailed = con.execute(
        """
        SELECT
            b.sample_id,
            q.query_text AS query,
            CASE
                WHEN q.dataset_source = 'dureader' AND COALESCE(r.hit_at_3, FALSE) THEN s.positive_context
                WHEN q.dataset_source = 'dureader' THEN COALESCE(s.negative_context, '')
                ELSE ''
            END AS retrieved_context,
            COALESCE(s.positive_context, '') AS reference_context,
            COALESCE(g.output_text, s.reference_output, '') AS output,
            b.final_badcase_tag AS badcase_tag,
            COALESCE(e.groundedness, r.context_recall, 0.0) AS evaluator_score,
            COALESCE(s.hallucination_label, '') AS hallucination_label,
            GREATEST(COALESCE(r.retrieval_latency_ms, 0), COALESCE(g.generation_latency_ms, 0)) AS latency_ms,
            q.dataset_source,
            q.experiment_group
        FROM fact_badcase b
        JOIN fact_query q
            ON b.query_id = q.query_id AND b.experiment_group = q.experiment_group
        JOIN dim_dataset_sample s
            ON q.sample_id = s.sample_id
        LEFT JOIN fact_retrieval r
            ON q.query_id = r.query_id AND q.experiment_group = r.experiment_group
        LEFT JOIN fact_generation g
            ON q.query_id = g.query_id AND q.experiment_group = g.experiment_group
        LEFT JOIN fact_evaluation e
            ON q.query_id = e.query_id AND q.experiment_group = e.experiment_group
        ORDER BY q.dataset_source, b.final_badcase_tag, b.sample_id
        """
    ).fetchdf()
    con.close()
    dist.to_csv(MART_DIR / "badcase_distribution.csv", index=False, encoding="utf-8")
    examples.to_csv(MART_DIR / "badcase_examples.csv", index=False, encoding="utf-8")
    detailed.to_csv(MART_DIR / "badcase_examples_detailed.csv", index=False, encoding="utf-8")
    print(f"Wrote badcase rows: {len(badcases):,}")


if __name__ == "__main__":
    main()
