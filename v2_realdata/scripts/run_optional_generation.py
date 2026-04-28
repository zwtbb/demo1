from __future__ import annotations

import argparse
import json
import time
from datetime import datetime, timedelta

import duckdb
import pandas as pd

from common import MART_DIR, db_path, load_config


def deterministic_mock_answer(query: str, context: str, prompt_policy: str) -> str:
    context = " ".join(str(context).split())
    query = " ".join(str(query).split())
    prefix = "Grounded answer" if "grounding" in prompt_policy else "Answer"
    evidence = context[:360] if context else "No reference context was available."
    return f"{prefix}: {evidence} Query intent: {query[:120]}"


def overlap_score(output: str, context: str) -> float:
    output_chars = set(str(output))
    context_chars = set(str(context))
    if not output_chars:
        return 0.0
    return len(output_chars & context_chars) / len(output_chars)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run optional small-sample mock-compatible generation.")
    parser.add_argument("--config", default=None)
    parser.add_argument("--sample-limit", type=int, default=100)
    parser.add_argument("--provider", default="deterministic_mock")
    args = parser.parse_args()
    config = load_config(args.config)
    limit = max(1, min(int(args.sample_limit), 200))
    con = duckdb.connect(str(db_path(config)))
    samples = con.execute(
        """
        SELECT
            q.query_id,
            q.sample_id,
            q.experiment_group,
            q.query_text,
            s.positive_context,
            s.reference_output
        FROM fact_query q
        JOIN dim_dataset_sample s
            ON q.sample_id = s.sample_id
        WHERE q.dataset_source = 'ragtruth'
        ORDER BY q.sample_id
        LIMIT ?
        """,
        [limit],
    ).fetchdf()
    con.close()
    rows = []
    for _, row in samples.iterrows():
        prompt_policy = config["experiment"]["groups"][row["experiment_group"]]["prompt_policy"]
        start = time.perf_counter()
        generated = deterministic_mock_answer(row["query_text"], row["positive_context"], prompt_policy)
        latency_ms = int((time.perf_counter() - start) * 1000) + 180
        rows.append(
            {
                "generation_sample_id": f"gen_{row['sample_id']}",
                "sample_id": row["sample_id"],
                "query_id": row["query_id"],
                "experiment_group": row["experiment_group"],
                "prompt_policy": prompt_policy,
                "provider": args.provider,
                "input_query": row["query_text"],
                "generated_output": generated,
                "reference_output": row["reference_output"],
                "latency_ms": latency_ms,
                "context_overlap_score": overlap_score(generated, row["positive_context"]),
                "refusal_flag": len(generated.strip()) == 0,
            }
        )
    generation = pd.DataFrame(rows)
    if generation.empty:
        metrics = pd.DataFrame(
            columns=["experiment_group", "sample_count", "avg_latency_ms", "refusal_rate", "avg_context_overlap_score"]
        )
    else:
        metrics = (
            generation.groupby("experiment_group", as_index=False)
            .agg(
                sample_count=("sample_id", "count"),
                avg_latency_ms=("latency_ms", "mean"),
                refusal_rate=("refusal_flag", "mean"),
                avg_context_overlap_score=("context_overlap_score", "mean"),
            )
            .sort_values("experiment_group")
        )
    events = []
    base_time = datetime(2026, 4, 28, 12, 0, 0)
    for idx, row in generation.reset_index(drop=True).iterrows():
        answer_time = base_time + timedelta(milliseconds=idx * 20)
        for offset, event_type in enumerate(["answer_returned", "evaluator_done"]):
            events.append(
                {
                    "event_id": f"optgen_{row['generation_sample_id']}_{event_type}",
                    "event_type": event_type,
                    "timestamp": answer_time + timedelta(milliseconds=offset * 5),
                    "session_id": f"s_{row['sample_id']}",
                    "query_id": row["query_id"],
                    "sample_id": row["sample_id"],
                    "dataset_source": "ragtruth",
                    "experiment_group": row["experiment_group"],
                    "metadata_json": json.dumps(
                        {
                            "source": "optional_mock_generation",
                            "provider": row["provider"],
                            "prompt_policy": row["prompt_policy"],
                            "generation_sample_id": row["generation_sample_id"],
                            "context_overlap_score": row["context_overlap_score"],
                            "latency_ms": row["latency_ms"],
                        },
                        ensure_ascii=False,
                    ),
                }
            )
    event_frame = pd.DataFrame(events)
    con = duckdb.connect(str(db_path(config)))
    con.execute(
        """
        CREATE TABLE IF NOT EXISTS fact_optional_generation (
            generation_sample_id VARCHAR,
            sample_id VARCHAR,
            query_id VARCHAR,
            experiment_group VARCHAR,
            prompt_policy VARCHAR,
            provider VARCHAR,
            input_query VARCHAR,
            generated_output VARCHAR,
            reference_output VARCHAR,
            latency_ms INTEGER,
            context_overlap_score DOUBLE,
            refusal_flag BOOLEAN
        )
        """
    )
    con.execute("DELETE FROM fact_optional_generation")
    con.execute("DELETE FROM raw_events WHERE event_id LIKE 'optgen_%'")
    if not generation.empty:
        con.register("optional_generation_frame", generation)
        con.execute("INSERT INTO fact_optional_generation SELECT * FROM optional_generation_frame")
        con.unregister("optional_generation_frame")
    if not event_frame.empty:
        con.register("optional_event_frame", event_frame)
        con.execute("INSERT INTO raw_events SELECT * FROM optional_event_frame")
        con.unregister("optional_event_frame")
    con.close()
    generation.to_csv(MART_DIR / "generation_samples.csv", index=False, encoding="utf-8")
    event_frame.to_csv(MART_DIR / "optional_generation_events.csv", index=False, encoding="utf-8")
    generation.to_csv(MART_DIR / "optional_generation_fact.csv", index=False, encoding="utf-8")
    metrics.to_csv(MART_DIR / "llm_eval_metrics.csv", index=False, encoding="utf-8")
    print(f"Wrote optional generation samples: {len(generation):,}")


if __name__ == "__main__":
    main()
