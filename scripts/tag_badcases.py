from __future__ import annotations

import argparse
from pathlib import Path
from typing import Callable

import duckdb
import pandas as pd

from config_utils import load_config


ROOT = Path(__file__).resolve().parents[1]
MART_DIR = ROOT / "data" / "mart"
PROCESSED_DIR = ROOT / "data" / "processed"
DB_PATH = MART_DIR / "ai_qna.duckdb"

BADCASE_COLUMNS = [
    "query_id",
    "intent",
    "channel",
    "group_name",
    "top1_score",
    "top3_avg_score",
    "hit_flag",
    "total_latency_ms",
    "thumbs_up",
    "solved_flag",
    "reask_within_10m",
    "refusal_flag",
    "final_badcase_tag",
]


def is_false(value: object) -> bool:
    return value is False or str(value).lower() == "false"


def build_rules(config: dict) -> dict[str, Callable[[pd.Series], bool]]:
    high_risk_intents = set(config["high_risk_intents"])
    return {
        "retrieval_miss": lambda row: row["top1_score"] < float(config["retrieval_miss_top1_threshold"]),
        "low_relevance": lambda row: (not bool(row["hit_flag"]))
        and row["top3_avg_score"] < float(config["low_relevance_top3_threshold"]),
        "incomplete_answer": lambda row: is_false(row["thumbs_up"]) and bool(row["reask_within_10m"]),
        "high_latency": lambda row: row["total_latency_ms"] > int(config["high_latency_threshold_ms"]),
        "improper_refusal": lambda row: bool(row["refusal_flag"]) and row["intent"] not in high_risk_intents,
        "hallucination_risk": lambda row: is_false(row["thumbs_up"]) and not bool(row["solved_flag"]),
    }


def classify_badcase(row: pd.Series, config: dict) -> str | None:
    rules = build_rules(config)
    for label in config["badcase_priority_order"]:
        if label not in rules:
            raise ValueError(f"Unknown badcase label in priority order: {label}")
        if rules[label](row):
            return label
    return None


def export_examples(frame: pd.DataFrame, config: dict) -> Path:
    examples = []
    sample_size = int(config["badcase_examples_per_class"])
    seed = int(config["random_seed"])
    for label in config["badcase_priority_order"]:
        subset = frame.loc[frame["final_badcase_tag"] == label, BADCASE_COLUMNS]
        if subset.empty:
            continue
        examples.append(subset.sample(n=min(sample_size, len(subset)), random_state=seed))

    examples_frame = pd.concat(examples, ignore_index=True) if examples else pd.DataFrame(columns=BADCASE_COLUMNS)
    output_path = MART_DIR / "badcase_examples.csv"
    examples_frame.to_csv(output_path, index=False, encoding="utf-8")
    return output_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Tag bad cases using configured deterministic rules.")
    parser.add_argument("--config", default=str(ROOT / "config.yaml"), help="Config YAML path.")
    args = parser.parse_args()
    config = load_config(args.config)

    if not DB_PATH.exists():
        raise FileNotFoundError(f"Missing DuckDB database. Run scripts/load_to_duckdb.py first: {DB_PATH}")
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    MART_DIR.mkdir(parents=True, exist_ok=True)

    con = duckdb.connect(str(DB_PATH))
    frame = con.execute(
        """
        SELECT
            q.query_id,
            q.intent,
            q.channel,
            e.group_name,
            r.hit_flag,
            r.top1_score,
            r.top3_avg_score,
            a.refusal_flag,
            a.total_latency_ms,
            f.thumbs_up,
            f.solved_flag,
            f.reask_within_10m
        FROM fact_query q
        JOIN fact_retrieval r USING (query_id)
        JOIN fact_answer a USING (query_id)
        JOIN fact_feedback f USING (query_id)
        JOIN fact_experiment_assignment e ON q.user_id = e.user_id
        """
    ).fetchdf()

    frame["final_badcase_tag"] = frame.apply(classify_badcase, axis=1, config=config)
    tagged_feedback = con.execute("SELECT * FROM fact_feedback").fetchdf()
    tagged_feedback = tagged_feedback.drop(columns=["manual_badcase_tag"]).merge(
        frame[["query_id", "final_badcase_tag"]].rename(columns={"final_badcase_tag": "manual_badcase_tag"}),
        on="query_id",
        how="left",
    )
    output_path = PROCESSED_DIR / "fact_feedback_tagged.csv"
    tagged_feedback.to_csv(output_path, index=False, encoding="utf-8")

    con.register("tagged_feedback", tagged_feedback)
    con.execute("DELETE FROM fact_feedback")
    con.execute("INSERT INTO fact_feedback SELECT * FROM tagged_feedback")
    con.unregister("tagged_feedback")

    examples_path = export_examples(frame, config)
    con.close()

    distribution = tagged_feedback["manual_badcase_tag"].fillna("not_badcase").value_counts()
    print(f"Wrote {output_path}")
    print(f"Wrote {examples_path}")
    print(distribution.to_string())


if __name__ == "__main__":
    main()
