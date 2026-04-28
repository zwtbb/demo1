from __future__ import annotations

import argparse
import json
from datetime import datetime, timedelta
from itertools import islice
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd

from common import RAW_DIR, db_path, ensure_dirs, load_config


def normalize_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, list):
        return "\n".join(normalize_text(item) for item in value)
    if isinstance(value, dict):
        return json.dumps(value, ensure_ascii=False)
    return str(value)


def load_hf_rows(dataset_id: str, split: str, limit: int, subset: str | None = None, streaming: bool = True) -> list[dict]:
    from datasets import load_dataset

    if subset:
        dataset = load_dataset(dataset_id, subset, split=split, streaming=streaming)
    else:
        dataset = load_dataset(dataset_id, split=split, streaming=streaming)
    return list(islice(dataset, limit))


def pick(row: dict, names: list[str], default: Any = None) -> Any:
    for name in names:
        if name in row and row[name] is not None:
            return row[name]
    return default


def normalize_dureader(rows: list[dict]) -> tuple[pd.DataFrame, pd.DataFrame]:
    samples = []
    docs = []
    for idx, row in enumerate(rows, start=1):
        sample_id = f"dureader_{idx:06d}"
        question = normalize_text(pick(row, ["anchor", "query", "question"]))
        positive = normalize_text(pick(row, ["positive", "pos", "positive_context"]))
        negative = normalize_text(pick(row, ["negative", "neg", "negative_context"]))
        samples.append(
            {
                "sample_id": sample_id,
                "dataset_source": "dureader",
                "task_type": "retrieval",
                "domain": "chinese_qa",
                "question": question,
                "positive_context": positive,
                "negative_context": negative,
                "reference_output": None,
                "hallucination_label": None,
                "quality": None,
            }
        )
        docs.extend(
            [
                {
                    "doc_id": f"{sample_id}_positive",
                    "sample_id": sample_id,
                    "dataset_source": "dureader",
                    "doc_role": "positive",
                    "doc_text": positive,
                },
                {
                    "doc_id": f"{sample_id}_negative",
                    "sample_id": sample_id,
                    "dataset_source": "dureader",
                    "doc_role": "negative",
                    "doc_text": negative,
                },
            ]
        )
    return pd.DataFrame(samples), pd.DataFrame(docs)


def extract_hallucination_label(row: dict) -> str:
    label = pick(
        row,
        [
            "hallucination_labels_processed",
            "hallucination_label",
            "hallucination_labels",
            "label",
            "labels",
        ],
    )
    if isinstance(label, dict):
        return json.dumps(label, ensure_ascii=False)
    if isinstance(label, list):
        if not label:
            return "none"
        return "|".join(str(item) for item in label)
    if label is None:
        return "unknown"
    return str(label)


def label_has_hallucination(label: str) -> bool:
    lowered = label.lower()
    negative_tokens = ["none", "no hallucination", "not hallucinated", "faithful", "0", "false"]
    if lowered.strip() in negative_tokens:
        return False
    return any(token in lowered for token in ["halluc", "conflict", "baseless", "evident", "inconsistent", "1", "true"])


def normalize_ragtruth(rows: list[dict]) -> tuple[pd.DataFrame, pd.DataFrame]:
    samples = []
    docs = []
    for idx, row in enumerate(rows, start=1):
        sample_id = f"ragtruth_{idx:06d}"
        question = normalize_text(pick(row, ["query", "question", "prompt", "source_info"], ""))
        context = normalize_text(pick(row, ["context", "contexts", "evidence", "documents"], ""))
        output = normalize_text(pick(row, ["output", "response", "answer"], ""))
        label = extract_hallucination_label(row)
        quality_raw = pick(row, ["quality", "score", "rating"], None)
        try:
            quality = float(quality_raw) if quality_raw is not None else None
        except (TypeError, ValueError):
            quality = None
        samples.append(
            {
                "sample_id": sample_id,
                "dataset_source": "ragtruth",
                "task_type": "groundedness",
                "domain": normalize_text(pick(row, ["task_type", "domain", "source"], "rag")),
                "question": question,
                "positive_context": context,
                "negative_context": None,
                "reference_output": output,
                "hallucination_label": label,
                "quality": quality,
            }
        )
        docs.append(
            {
                "doc_id": f"{sample_id}_context",
                "sample_id": sample_id,
                "dataset_source": "ragtruth",
                "doc_role": "context",
                "doc_text": context,
            }
        )
    return pd.DataFrame(samples), pd.DataFrame(docs)


def build_events(samples: pd.DataFrame, config: dict) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    seed = int(config["random_seed"])
    experiment_name = config["experiment"]["name"]
    start = datetime(2026, 4, 27, 10, 0, 0)
    sessions = []
    queries = []
    assignments = []
    events = []
    for idx, row in samples.reset_index(drop=True).iterrows():
        group = "A" if hash(f"{row.sample_id}_{seed}") % 2 == 0 else "B"
        session_id = f"s_{row.sample_id}"
        query_id = f"q_{row.sample_id}"
        timestamp = start + timedelta(seconds=idx * 3)
        sessions.append(
            {
                "session_id": session_id,
                "sample_id": row.sample_id,
                "dataset_source": row.dataset_source,
                "experiment_group": group,
                "session_start_time": timestamp,
                "session_end_time": timestamp + timedelta(seconds=5),
            }
        )
        queries.append(
            {
                "query_id": query_id,
                "session_id": session_id,
                "sample_id": row.sample_id,
                "dataset_source": row.dataset_source,
                "experiment_group": group,
                "query_text": row.question,
                "query_time": timestamp + timedelta(milliseconds=200),
            }
        )
        assignments.append(
            {
                "sample_id": row.sample_id,
                "experiment_name": experiment_name,
                "experiment_group": group,
                "assign_time": timestamp,
            }
        )
        event_types = [
            "session_start",
            "query_submit",
            "retrieval_done",
            "answer_returned",
            "evaluator_done",
            "session_end",
        ]
        for offset, event_type in enumerate(event_types):
            events.append(
                {
                    "event_id": f"e_{row.sample_id}_{event_type}",
                    "event_type": event_type,
                    "timestamp": timestamp + timedelta(milliseconds=offset * 500),
                    "session_id": session_id,
                    "query_id": query_id,
                    "sample_id": row.sample_id,
                    "dataset_source": row.dataset_source,
                    "experiment_group": group,
                    "metadata_json": json.dumps({"task_type": row.task_type, "domain": row.domain}, ensure_ascii=False),
                }
            )
    return pd.DataFrame(events), pd.DataFrame(sessions), pd.DataFrame(queries), pd.DataFrame(assignments)


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest real public RAG evaluation datasets.")
    parser.add_argument("--config", default=None)
    args = parser.parse_args()
    config = load_config(args.config)
    ensure_dirs()

    dureader_cfg = config["datasets"]["dureader"]
    ragtruth_cfg = config["datasets"]["ragtruth"]
    dureader_rows = load_hf_rows(
        dureader_cfg["hf_id"],
        dureader_cfg["split"],
        int(config["sample_limits"]["dureader"]),
        subset=dureader_cfg.get("subset"),
        streaming=bool(dureader_cfg.get("streaming", True)),
    )
    ragtruth_rows = load_hf_rows(
        ragtruth_cfg["hf_id"],
        ragtruth_cfg["split"],
        int(config["sample_limits"]["ragtruth"]),
        subset=ragtruth_cfg.get("subset"),
        streaming=bool(ragtruth_cfg.get("streaming", True)),
    )

    dureader_samples, dureader_docs = normalize_dureader(dureader_rows)
    ragtruth_samples, ragtruth_docs = normalize_ragtruth(ragtruth_rows)
    samples = pd.concat([dureader_samples, ragtruth_samples], ignore_index=True)
    docs = pd.concat([dureader_docs, ragtruth_docs], ignore_index=True)
    events, sessions, queries, assignments = build_events(samples, config)

    outputs = {
        "dim_dataset_sample.csv": samples,
        "dim_document.csv": docs,
        "raw_events.csv": events,
        "dim_session.csv": sessions,
        "fact_query.csv": queries,
        "fact_experiment_assignment.csv": assignments,
    }
    for filename, frame in outputs.items():
        frame.to_csv(RAW_DIR / filename, index=False, encoding="utf-8")

    database_path = db_path(config)
    database_path.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(database_path))
    con.execute((Path(__file__).resolve().parents[1] / "sql" / "01_create_tables.sql").read_text(encoding="utf-8"))
    table_map = {
        "dim_dataset_sample": samples,
        "dim_document": docs,
        "raw_events": events,
        "dim_session": sessions,
        "fact_query": queries,
        "fact_experiment_assignment": assignments,
    }
    for table, frame in table_map.items():
        con.execute(f"DELETE FROM {table}")
        con.register("frame_to_load", frame)
        con.execute(f"INSERT INTO {table} SELECT * FROM frame_to_load")
        con.unregister("frame_to_load")
    con.close()
    print(f"Ingested DuReader rows: {len(dureader_samples):,}")
    print(f"Ingested RAGTruth rows: {len(ragtruth_samples):,}")
    print(f"DuckDB ready: {database_path}")


if __name__ == "__main__":
    main()
