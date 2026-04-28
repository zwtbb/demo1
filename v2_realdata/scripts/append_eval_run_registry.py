from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone

import duckdb
import pandas as pd

from common import MART_DIR, db_path, load_config
from run_evaluators import EVALUATOR_VERSION


REGISTRY_COLUMNS = [
    "run_id",
    "run_time",
    "dataset_version",
    "sample_limit",
    "experiment_group",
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
]


def config_hash(config: dict) -> str:
    payload = json.dumps(config, sort_keys=True, ensure_ascii=False)
    return hashlib.sha1(payload.encode("utf-8")).hexdigest()[:8]


def main() -> None:
    parser = argparse.ArgumentParser(description="Append v2 evaluation run registry rows.")
    parser.add_argument("--config", default=None)
    args = parser.parse_args()
    config = load_config(args.config)
    run_time = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    run_id = f"{run_time.replace(':', '').replace('+', 'Z')}_s{config['random_seed']}_{config_hash(config)}"
    dataset_version = json.dumps(
        {
            "dureader": config["datasets"]["dureader"],
            "ragtruth": config["datasets"]["ragtruth"],
        },
        ensure_ascii=False,
        sort_keys=True,
    )
    sample_limit = json.dumps(config["sample_limits"], ensure_ascii=False, sort_keys=True)

    con = duckdb.connect(str(db_path(config)))
    retrieval = pd.read_csv(MART_DIR / "retrieval_metrics.csv")
    evaluation = pd.read_csv(MART_DIR / "evaluation_metrics.csv")
    generation = pd.read_csv(MART_DIR / "generation_metrics.csv")
    badcase = con.execute(
        """
        SELECT
            q.experiment_group,
            COUNT(DISTINCT b.query_id) * 1.0 / NULLIF(COUNT(DISTINCT q.query_id), 0) AS bad_case_rate
        FROM fact_query q
        LEFT JOIN fact_badcase b
            ON q.query_id = b.query_id AND q.experiment_group = b.experiment_group
        GROUP BY 1
        ORDER BY 1
        """
    ).fetchdf()
    con.close()

    rows = []
    for group in ["A", "B"]:
        group_cfg = config["experiment"]["groups"][group]
        retrieval_row = retrieval.loc[retrieval["experiment_group"] == group].iloc[0]
        evaluation_row = evaluation.loc[evaluation["experiment_group"] == group].iloc[0]
        generation_row = generation.loc[generation["experiment_group"] == group].iloc[0]
        badcase_row = badcase.loc[badcase["experiment_group"] == group].iloc[0]
        avg_latency = float(retrieval_row["avg_retrieval_latency_ms"]) + float(generation_row["avg_generation_latency_ms"])
        retriever = str(group_cfg["retriever"])
        rows.append(
            {
                "run_id": run_id,
                "run_time": run_time,
                "dataset_version": dataset_version,
                "sample_limit": sample_limit,
                "experiment_group": group,
                "retriever_type": retriever,
                "top_k": int(group_cfg["top_k"]),
                "reranker_enabled": "rerank" in retriever.lower(),
                "prompt_policy": group_cfg["prompt_policy"],
                "evaluator_version": EVALUATOR_VERSION,
                "seed": int(config["random_seed"]),
                "hit_at_3": float(retrieval_row["hit_at_3"]),
                "mrr": float(retrieval_row["mrr"]),
                "hallucination_rate": float(evaluation_row["hallucination_rate"]),
                "bad_case_rate": float(badcase_row["bad_case_rate"]),
                "avg_latency_ms": avg_latency,
            }
        )
    new_rows = pd.DataFrame(rows, columns=REGISTRY_COLUMNS)
    path = MART_DIR / "eval_run_registry.csv"
    if path.exists() and path.stat().st_size > 0:
        existing = pd.read_csv(path)
        registry = pd.concat([existing, new_rows], ignore_index=True)
    else:
        registry = new_rows
    registry.to_csv(path, index=False, encoding="utf-8")
    print(f"Appended eval run registry rows: {len(new_rows):,}")


if __name__ == "__main__":
    main()
