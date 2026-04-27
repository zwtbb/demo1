from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from scipy import stats

from config_utils import load_config


ROOT = Path(__file__).resolve().parents[1]
MART_DIR = ROOT / "data" / "mart"
DB_PATH = MART_DIR / "ai_qna.duckdb"

BINARY_QUERY_METRICS = {
    "solved_rate": ("solved_flag", "all"),
    "satisfaction_rate": ("thumbs_up", "feedback"),
    "reask_rate": ("reask_within_10m", "all"),
    "feedback_rate": ("has_feedback", "all"),
    "bad_case_rate": ("is_badcase", "all"),
    "refusal_rate": ("refusal_flag", "all"),
}


def proportion_result(metric: str, a_success: int, a_total: int, b_success: int, b_total: int) -> dict:
    a_value = a_success / a_total if a_total else float("nan")
    b_value = b_success / b_total if b_total else float("nan")
    diff = b_value - a_value
    pooled = (a_success + b_success) / (a_total + b_total)
    se_pooled = math.sqrt(pooled * (1 - pooled) * (1 / a_total + 1 / b_total)) if a_total and b_total else float("nan")
    z_score = diff / se_pooled if se_pooled else 0.0
    p_value = 2 * (1 - stats.norm.cdf(abs(z_score))) if not math.isnan(se_pooled) else float("nan")
    se_unpooled = math.sqrt(a_value * (1 - a_value) / a_total + b_value * (1 - b_value) / b_total)
    return {
        "metric": metric,
        "analysis_unit": "query_id",
        "group_a_n": int(a_total),
        "group_b_n": int(b_total),
        "group_a_value": a_value,
        "group_b_value": b_value,
        "absolute_diff": diff,
        "relative_uplift": diff / a_value if a_value else None,
        "ci95_low": diff - 1.96 * se_unpooled,
        "ci95_high": diff + 1.96 * se_unpooled,
        "p_value": p_value,
        "method": "two_proportion_z_test_unpooled_ci",
    }


def user_level_result(metric: str, frame: pd.DataFrame) -> dict:
    a_values = frame.loc[frame["group_name"] == "A", metric].dropna().to_numpy(dtype=float)
    b_values = frame.loc[frame["group_name"] == "B", metric].dropna().to_numpy(dtype=float)
    a_mean = float(np.mean(a_values))
    b_mean = float(np.mean(b_values))
    diff = b_mean - a_mean
    test = stats.ttest_ind(b_values, a_values, equal_var=False, nan_policy="omit")
    se = math.sqrt(np.var(a_values, ddof=1) / len(a_values) + np.var(b_values, ddof=1) / len(b_values))
    return {
        "metric": metric,
        "analysis_unit": "user_id",
        "group_a_n": int(len(a_values)),
        "group_b_n": int(len(b_values)),
        "group_a_value": a_mean,
        "group_b_value": b_mean,
        "absolute_diff": diff,
        "relative_uplift": diff / a_mean if a_mean else None,
        "ci95_low": diff - 1.96 * se,
        "ci95_high": diff + 1.96 * se,
        "p_value": float(test.pvalue),
        "method": "welch_t_test_on_user_level_rates",
    }


def bootstrap_p90_latency(frame: pd.DataFrame, config: dict) -> dict:
    seed = int(config["random_seed"])
    iterations = int(config["bootstrap_iterations"])
    rng = np.random.default_rng(seed)
    a = frame.loc[frame["group_name"] == "A", "total_latency_ms"].to_numpy(dtype=float)
    b = frame.loc[frame["group_name"] == "B", "total_latency_ms"].to_numpy(dtype=float)
    a_value = float(np.quantile(a, 0.9))
    b_value = float(np.quantile(b, 0.9))
    observed = b_value - a_value
    boot_diffs = np.empty(iterations)
    for idx in range(iterations):
        a_sample = rng.choice(a, size=len(a), replace=True)
        b_sample = rng.choice(b, size=len(b), replace=True)
        boot_diffs[idx] = np.quantile(b_sample, 0.9) - np.quantile(a_sample, 0.9)
    centered = boot_diffs - observed
    p_value = float(np.mean(np.abs(centered) >= abs(observed)))
    return {
        "metric": "p90_latency_ms",
        "analysis_unit": "query_id",
        "group_a_n": int(len(a)),
        "group_b_n": int(len(b)),
        "group_a_value": a_value,
        "group_b_value": b_value,
        "absolute_diff": observed,
        "relative_uplift": observed / a_value if a_value else None,
        "ci95_low": float(np.quantile(boot_diffs, 0.025)),
        "ci95_high": float(np.quantile(boot_diffs, 0.975)),
        "p_value": p_value,
        "method": f"deterministic_bootstrap_p90_{iterations}_iterations",
    }


def load_analysis_frame(exp_name: str) -> pd.DataFrame:
    con = duckdb.connect(str(DB_PATH))
    frame = con.execute(
        """
        SELECT
            q.query_id,
            q.user_id,
            e.group_name,
            f.solved_flag,
            f.thumbs_up,
            f.reask_within_10m,
            CASE WHEN f.thumbs_up IS NOT NULL THEN TRUE ELSE FALSE END AS has_feedback,
            CASE WHEN f.manual_badcase_tag IS NOT NULL AND f.manual_badcase_tag <> '' THEN TRUE ELSE FALSE END AS is_badcase,
            a.refusal_flag,
            a.total_latency_ms
        FROM fact_query q
        JOIN fact_feedback f USING (query_id)
        JOIN fact_answer a USING (query_id)
        JOIN fact_experiment_assignment e ON q.user_id = e.user_id
        WHERE e.exp_name = ?
        """,
        [exp_name],
    ).fetchdf()
    con.close()
    return frame


def query_metric_results(frame: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for metric, (column, denominator) in BINARY_QUERY_METRICS.items():
        if denominator == "feedback":
            scoped = frame.loc[frame["has_feedback"]]
        else:
            scoped = frame
        a = scoped.loc[scoped["group_name"] == "A", column]
        b = scoped.loc[scoped["group_name"] == "B", column]
        rows.append(proportion_result(metric, int(a.sum()), int(a.count()), int(b.sum()), int(b.count())))
    return pd.DataFrame(rows)


def user_metric_results(frame: pd.DataFrame) -> pd.DataFrame:
    user_rates = (
        frame.assign(
            thumbs_up_for_mean=frame["thumbs_up"].astype("float"),
            solved_rate=frame["solved_flag"].astype("float"),
            reask_rate=frame["reask_within_10m"].astype("float"),
            feedback_rate=frame["has_feedback"].astype("float"),
            bad_case_rate=frame["is_badcase"].astype("float"),
        )
        .groupby(["user_id", "group_name"], as_index=False)
        .agg(
            solved_rate=("solved_rate", "mean"),
            satisfaction_rate=("thumbs_up_for_mean", "mean"),
            reask_rate=("reask_rate", "mean"),
            feedback_rate=("feedback_rate", "mean"),
            bad_case_rate=("bad_case_rate", "mean"),
        )
    )
    return pd.DataFrame(
        [
            user_level_result(metric, user_rates)
            for metric in ["solved_rate", "satisfaction_rate", "reask_rate", "feedback_rate", "bad_case_rate"]
        ]
    )


def guardrail_results(frame: pd.DataFrame, config: dict, query_results: pd.DataFrame) -> pd.DataFrame:
    latency = bootstrap_p90_latency(frame, config)
    badcase = query_results.loc[query_results["metric"] == "bad_case_rate"].iloc[0].to_dict()
    refusal = query_results.loc[query_results["metric"] == "refusal_rate"].iloc[0].to_dict()
    guardrails = pd.DataFrame([latency, badcase, refusal])
    latency_warn = latency["relative_uplift"] > float(config["guardrail_latency_lift_threshold"])
    badcase_warn = badcase["absolute_diff"] > float(config["guardrail_badcase_delta_threshold"])
    guardrails["guardrail_status"] = "ok"
    guardrails.loc[guardrails["metric"] == "p90_latency_ms", "guardrail_status"] = "warn" if latency_warn else "ok"
    guardrails.loc[guardrails["metric"] == "bad_case_rate", "guardrail_status"] = "warn" if badcase_warn else "ok"
    return guardrails


def write_legacy_outputs(query_results: pd.DataFrame, guardrails: pd.DataFrame, frame: pd.DataFrame, summary: dict) -> None:
    group_metrics = (
        frame.groupby("group_name")
        .agg(
            query_count=("query_id", "count"),
            solved_count=("solved_flag", "sum"),
            solved_rate=("solved_flag", "mean"),
            satisfaction_rate=("thumbs_up", "mean"),
            reask_rate=("reask_within_10m", "mean"),
            feedback_rate=("has_feedback", "mean"),
            bad_case_rate=("is_badcase", "mean"),
            p90_latency_ms=("total_latency_ms", lambda values: float(np.quantile(values, 0.9))),
        )
        .reset_index()
    )
    group_metrics.to_csv(MART_DIR / "ab_group_metrics.csv", index=False, encoding="utf-8")

    primary = query_results.loc[query_results["metric"] == "solved_rate"].iloc[0]
    latency = guardrails.loc[guardrails["metric"] == "p90_latency_ms"].iloc[0]
    badcase = guardrails.loc[guardrails["metric"] == "bad_case_rate"].iloc[0]
    legacy = {
        "metric": "solved_rate",
        "group_a_query_count": int(primary["group_a_n"]),
        "group_b_query_count": int(primary["group_b_n"]),
        "group_a_solved_rate": float(primary["group_a_value"]),
        "group_b_solved_rate": float(primary["group_b_value"]),
        "uplift_abs": float(primary["absolute_diff"]),
        "uplift_relative": float(primary["relative_uplift"]),
        "ci95_low": float(primary["ci95_low"]),
        "ci95_high": float(primary["ci95_high"]),
        "p_value": float(primary["p_value"]),
        "group_a_p90_latency_ms": float(latency["group_a_value"]),
        "group_b_p90_latency_ms": float(latency["group_b_value"]),
        "p90_latency_lift": float(latency["relative_uplift"]),
        "group_a_bad_case_rate": float(badcase["group_a_value"]),
        "group_b_bad_case_rate": float(badcase["group_b_value"]),
        "bad_case_rate_delta": float(badcase["absolute_diff"]),
        "guardrail_status": summary["overall_guardrail_status"],
    }
    (MART_DIR / "ab_test_result.json").write_text(json.dumps(legacy, ensure_ascii=False, indent=2), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run query-level and user-level A/B analysis.")
    parser.add_argument("--config", default=str(ROOT / "config.yaml"), help="Config YAML path.")
    args = parser.parse_args()
    config = load_config(args.config)

    if not DB_PATH.exists():
        raise FileNotFoundError(f"Missing DuckDB database. Run scripts/load_to_duckdb.py first: {DB_PATH}")
    MART_DIR.mkdir(parents=True, exist_ok=True)

    frame = load_analysis_frame(str(config["experiment_name"]))
    if set(frame["group_name"]) != {"A", "B"}:
        raise ValueError("A/B metrics require exactly groups A and B.")

    query_results = query_metric_results(frame)
    user_results = user_metric_results(frame)
    guardrails = guardrail_results(frame, config, query_results)

    primary_query = query_results.loc[query_results["metric"] == "solved_rate"].iloc[0].to_dict()
    primary_user = user_results.loc[user_results["metric"] == "solved_rate"].iloc[0].to_dict()
    overall_guardrail = "guardrail_warn" if (guardrails["guardrail_status"] == "warn").any() else "guardrail_ok"
    summary = {
        "experiment_name": config["experiment_name"],
        "randomization_unit": "user_id",
        "primary_analysis_unit": "query_id",
        "sensitivity_analysis_unit": "user_id",
        "primary_metric": "solved_rate",
        "query_level_primary": primary_query,
        "user_level_sensitivity": primary_user,
        "overall_guardrail_status": overall_guardrail,
    }

    query_results.to_csv(MART_DIR / "ab_query_metrics.csv", index=False, encoding="utf-8")
    user_results.to_csv(MART_DIR / "ab_user_metrics.csv", index=False, encoding="utf-8")
    guardrails.to_csv(MART_DIR / "ab_guardrail_metrics.csv", index=False, encoding="utf-8")
    (MART_DIR / "ab_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    write_legacy_outputs(query_results, guardrails, frame, summary)

    print(query_results.to_string(index=False))
    print(user_results.to_string(index=False))
    print(guardrails.to_string(index=False))
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
