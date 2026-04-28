from __future__ import annotations

import argparse
import json
import time

import duckdb
import pandas as pd

from common import MART_DIR, db_path, load_config


EVALUATOR_VERSION = "ragtruth_label_calibrated_v2_1"


def _numeric_positive(value: object) -> bool:
    if value is None:
        return False
    if isinstance(value, bool):
        return value
    try:
        return float(value) > 0
    except (TypeError, ValueError):
        return str(value).strip().lower() in {"true", "yes", "hallucinated"}


def parse_ragtruth_label(label: object) -> dict:
    """Parse RAGTruth processed labels without treating JSON field names as positive labels."""
    raw = "" if label is None else str(label).strip()
    if raw == "" or raw.lower() in {"none", "0", "false", "no hallucination", "faithful"}:
        return {
            "hallucination_flag": False,
            "hallucination_type": "none",
            "parse_status": "parsed_empty_or_negative_token",
            "debug_reason": "empty or explicit negative label",
        }
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        lowered = raw.lower()
        if "no hallucination" in lowered or lowered in {"false", "faithful"}:
            return {
                "hallucination_flag": False,
                "hallucination_type": "none",
                "parse_status": "parsed_text_negative",
                "debug_reason": "text label indicates no hallucination",
            }
        positive_tokens = ["hallucination", "inconsistent", "unsupported"]
        flag = any(token in lowered for token in positive_tokens)
        return {
            "hallucination_flag": flag,
            "hallucination_type": "unknown" if flag else "none",
            "parse_status": "experimental_proxy",
            "debug_reason": "non-json label parsed by conservative text fallback",
        }
    if not isinstance(parsed, dict):
        return {
            "hallucination_flag": False,
            "hallucination_type": "unknown",
            "parse_status": "experimental_proxy",
            "debug_reason": "json label is not a dict",
        }
    conflict = _numeric_positive(parsed.get("evident_conflict"))
    baseless = _numeric_positive(parsed.get("baseless_info"))
    if conflict:
        h_type = "conflict"
    elif baseless:
        h_type = "baseless"
    else:
        h_type = "none"
    return {
        "hallucination_flag": conflict or baseless,
        "hallucination_type": h_type,
        "parse_status": "parsed_json",
        "debug_reason": f"evident_conflict={parsed.get('evident_conflict')}; baseless_info={parsed.get('baseless_info')}",
    }


def export_label_audit(samples: pd.DataFrame, seed: int) -> None:
    frame = samples.copy()
    parsed = frame["hallucination_label"].apply(parse_ragtruth_label).apply(pd.Series)
    frame = pd.concat([frame, parsed], axis=1)
    audit = pd.DataFrame(
        {
            "sample_id": frame["sample_id"],
            "raw_hallucination_label": frame["hallucination_label"],
            "parsed_hallucination_flag": frame["hallucination_flag"],
            "parsed_hallucination_type": frame["hallucination_type"],
            "parse_status": frame["parse_status"],
            "debug_reason": frame["debug_reason"],
            "query_preview": frame["question"].fillna("").str.slice(0, 220),
            "output_preview": frame["reference_output"].fillna("").str.slice(0, 260),
            "context_preview": frame["positive_context"].fillna("").str.slice(0, 260),
        }
    )
    audit = audit.sample(n=min(50, len(audit)), random_state=seed).sort_values("sample_id")
    audit.to_csv(MART_DIR / "ragtruth_label_audit_samples.csv", index=False, encoding="utf-8")


def build_generation_eval(samples: pd.DataFrame, group: str, prompt_policy: str) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    gen_rows = []
    eval_rows = []
    feedback_rows = []
    for idx, row in samples.iterrows():
        query_id = f"q_{row['sample_id']}"
        start = time.perf_counter()
        output = row["reference_output"] or ""
        label = row["hallucination_label"] or "unknown"
        parsed_label = parse_ragtruth_label(label)
        flag = bool(parsed_label["hallucination_flag"])
        h_type = str(parsed_label["hallucination_type"])
        context = row["positive_context"] or ""
        overlap = len(set(str(output)) & set(str(context))) / max(len(set(str(output))), 1)
        faithfulness = max(0.0, min(1.0, overlap if not flag else overlap * 0.65))
        groundedness = 1.0 - float(flag) * 0.55
        relevancy = 0.7 + min(len(str(output)) / 5000, 0.25)
        latency = int((time.perf_counter() - start) * 1000) + (120 if group == "A" else 150)
        gen_rows.append(
            {
                "query_id": query_id,
                "sample_id": row["sample_id"],
                "experiment_group": group,
                "prompt_policy": prompt_policy,
                "output_text": output,
                "refusal_flag": len(str(output).strip()) == 0,
                "generation_latency_ms": latency,
            }
        )
        eval_rows.append(
            {
                "query_id": query_id,
                "sample_id": row["sample_id"],
                "experiment_group": group,
                "dataset_source": row["dataset_source"],
                "response_relevancy": relevancy,
                "faithfulness": faithfulness,
                "groundedness": groundedness,
                "hallucination_flag": flag,
                "hallucination_type": h_type,
                "quality": row["quality"],
                "evaluator_name": EVALUATOR_VERSION,
            }
        )
        feedback_rows.append(
            {
                "query_id": query_id,
                "sample_id": row["sample_id"],
                "experiment_group": group,
                "thumb_up": not flag,
                "thumb_down": flag,
                "regenerate": flag,
                "followup_query": flag,
            }
        )
    return pd.DataFrame(gen_rows), pd.DataFrame(eval_rows), pd.DataFrame(feedback_rows)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run RAGTruth groundedness evaluators and feedback proxy.")
    parser.add_argument("--config", default=None)
    args = parser.parse_args()
    config = load_config(args.config)
    con = duckdb.connect(str(db_path(config)))
    samples = con.execute("SELECT * FROM dim_dataset_sample WHERE dataset_source = 'ragtruth'").fetchdf()
    export_label_audit(samples, int(config["random_seed"]))
    generated = []
    evaluated = []
    feedback = []
    for group in ["A", "B"]:
        gen_frame, eval_frame, feedback_frame = build_generation_eval(
            samples, group, config["experiment"]["groups"][group]["prompt_policy"]
        )
        generated.append(gen_frame)
        evaluated.append(eval_frame)
        feedback.append(feedback_frame)
    generation = pd.concat(generated, ignore_index=True)
    evaluation = pd.concat(evaluated, ignore_index=True)
    feedback_frame = pd.concat(feedback, ignore_index=True)
    for table, frame in [
        ("fact_generation", generation),
        ("fact_evaluation", evaluation),
        ("fact_feedback", feedback_frame),
    ]:
        con.execute(f"DELETE FROM {table}")
        con.register("frame_to_load", frame)
        con.execute(f"INSERT INTO {table} SELECT * FROM frame_to_load")
        con.unregister("frame_to_load")
    con.close()
    print(f"Wrote generation rows: {len(generation):,}")
    print(f"Wrote evaluation rows: {len(evaluation):,}")


if __name__ == "__main__":
    main()
