from __future__ import annotations

import argparse
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
from faker import Faker

from config_utils import load_config


ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"

INTENTS = ["退款", "发票", "订单查询", "改地址", "优惠券", "账号登录", "售后", "物流"]
CHANNELS = ["app", "web", "miniapp"]
USER_TIERS = ["new", "normal", "vip"]
USER_SOURCES = ["organic", "paid_ads", "referral", "crm"]
EXP_NAME = "rag_strategy_v1"

QUERY_TEMPLATES = {
    "退款": ["我的订单怎么退款？", "退款多久到账？", "已经申请退款了还能取消吗？"],
    "发票": ["怎么开发票？", "发票抬头可以修改吗？", "电子发票在哪里下载？"],
    "订单查询": ["帮我查一下订单状态", "订单为什么还没确认？", "我想看最近的订单"],
    "改地址": ["下单后还能改地址吗？", "收货地址填错了怎么办？", "帮我修改配送地址"],
    "优惠券": ["优惠券为什么不能用？", "哪里可以领取优惠券？", "优惠券过期还能恢复吗？"],
    "账号登录": ["账号登录不上怎么办？", "收不到验证码怎么办？", "怎么找回账号？"],
    "售后": ["商品坏了怎么申请售后？", "售后进度怎么查？", "换货需要多久？"],
    "物流": ["物流为什么不更新？", "包裹什么时候送到？", "能不能改配送时间？"],
}

INTENT_DIFFICULTY = {
    "订单查询": 0.08,
    "物流": 0.05,
    "发票": 0.02,
    "优惠券": -0.01,
    "账号登录": -0.03,
    "改地址": -0.05,
    "退款": -0.07,
    "售后": -0.10,
}


def clip_probability(values: np.ndarray | float) -> np.ndarray | float:
    return np.clip(values, 0.02, 0.98)


def make_users(rng: np.random.Generator, user_count: int) -> pd.DataFrame:
    today = datetime(2026, 4, 27)
    rows = []
    for idx in range(user_count):
        register_date = today - timedelta(days=int(rng.integers(1, 365)))
        user_tier = rng.choice(USER_TIERS, p=[0.30, 0.55, 0.15])
        rows.append(
            {
                "user_id": f"U{idx + 1:06d}",
                "register_date": register_date.date().isoformat(),
                "user_tier": user_tier,
                "user_source": rng.choice(USER_SOURCES, p=[0.45, 0.25, 0.20, 0.10]),
                "channel_first": rng.choice(CHANNELS, p=[0.55, 0.30, 0.15]),
                "is_new_user": user_tier == "new" or register_date >= today - timedelta(days=30),
            }
        )
    return pd.DataFrame(rows)


def make_assignments(rng: np.random.Generator, users: pd.DataFrame, exp_name: str) -> pd.DataFrame:
    start = datetime(2026, 3, 1, 9, 0, 0)
    groups = rng.choice(["A", "B"], size=len(users), p=[0.5, 0.5])
    assign_offsets = rng.integers(0, 7 * 24 * 60, size=len(users))
    return pd.DataFrame(
        {
            "user_id": users["user_id"],
            "exp_name": exp_name,
            "group_name": groups,
            "assign_time": [
                (start + timedelta(minutes=int(offset))).strftime("%Y-%m-%d %H:%M:%S")
                for offset in assign_offsets
            ],
        }
    )


def make_queries(
    rng: np.random.Generator,
    users: pd.DataFrame,
    assignments: pd.DataFrame,
    query_count: int,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    user_ids = rng.choice(users["user_id"].to_numpy(), size=query_count, replace=True)
    user_to_group = dict(zip(assignments["user_id"], assignments["group_name"], strict=True))
    groups = np.array([user_to_group[user_id] for user_id in user_ids])
    start_time = datetime(2026, 3, 15, 0, 0, 0)
    minute_offsets = rng.integers(0, 42 * 24 * 60, size=query_count)
    intents = rng.choice(
        INTENTS,
        size=query_count,
        p=[0.18, 0.10, 0.17, 0.09, 0.12, 0.11, 0.12, 0.11],
    )
    channels = rng.choice(CHANNELS, size=query_count, p=[0.58, 0.27, 0.15])

    query_rows = []
    for idx in range(query_count):
        intent = intents[idx]
        query_rows.append(
            {
                "query_id": f"Q{idx + 1:08d}",
                "user_id": user_ids[idx],
                "session_id": f"S{rng.integers(1, query_count // 2 + 2):08d}",
                "query_time": (start_time + timedelta(minutes=int(minute_offsets[idx]))).strftime(
                    "%Y-%m-%d %H:%M:%S"
                ),
                "intent": intent,
                "query_text": rng.choice(QUERY_TEMPLATES[intent]),
                "channel": channels[idx],
            }
        )
    queries = pd.DataFrame(query_rows)

    difficulty = np.array([INTENT_DIFFICULTY[intent] for intent in intents])
    group_lift = np.where(groups == "B", 0.08, 0.0)
    channel_effect = np.select(
        [channels == "app", channels == "web", channels == "miniapp"],
        [0.03, 0.0, -0.02],
        default=0.0,
    )
    hit_prob = clip_probability(0.72 + difficulty + group_lift + channel_effect)
    hit_flag = rng.random(query_count) < hit_prob
    top1_score = np.where(
        hit_flag,
        rng.normal(0.68 + group_lift / 2, 0.12, query_count),
        rng.normal(0.30 + group_lift / 4, 0.10, query_count),
    )
    top1_score = np.clip(top1_score, 0.05, 0.98)
    top3_avg_score = np.clip(top1_score - rng.normal(0.04, 0.04, query_count), 0.03, 0.96)
    retrieved_doc_count = np.where(hit_flag, rng.integers(3, 9, query_count), rng.integers(0, 4, query_count))
    retrieval_latency = rng.normal(460, 120, query_count) + np.where(groups == "B", 80, 0)
    retrieval_latency = np.clip(retrieval_latency, 120, 1400).astype(int)
    retrieval = pd.DataFrame(
        {
            "query_id": queries["query_id"],
            "retrieved_doc_count": retrieved_doc_count,
            "top1_score": np.round(top1_score, 4),
            "top3_avg_score": np.round(top3_avg_score, 4),
            "hit_flag": hit_flag,
            "retrieval_latency_ms": retrieval_latency,
        }
    )

    refusal_prob = clip_probability(0.035 + np.where(hit_flag, -0.01, 0.03) + np.where(groups == "B", -0.005, 0.0))
    refusal_flag = rng.random(query_count) < refusal_prob
    answer_length = np.where(
        refusal_flag,
        rng.integers(30, 90, query_count),
        rng.normal(230 + np.where(groups == "B", 25, 0), 70, query_count),
    )
    answer_length = np.clip(answer_length, 20, 560).astype(int)
    answer_latency = rng.normal(760, 210, query_count) + np.where(groups == "B", 90, 0)
    answer_latency += np.where(answer_length > 300, 120, 0)
    answer_latency = np.clip(answer_latency, 180, 1900).astype(int)
    total_latency = retrieval_latency + answer_latency + rng.integers(30, 160, query_count)
    answer = pd.DataFrame(
        {
            "query_id": queries["query_id"],
            "model_version": np.where(groups == "B", "rag-v2", "rag-v1"),
            "prompt_version": np.where(groups == "B", "optimized_prompt", "baseline_prompt"),
            "answer_length": answer_length,
            "answer_latency_ms": answer_latency,
            "refusal_flag": refusal_flag,
            "total_latency_ms": total_latency,
        }
    )

    solved_prob = (
        0.43
        + np.where(hit_flag, 0.23, -0.12)
        + np.where(groups == "B", 0.04, 0.0)
        + difficulty
        - np.where(refusal_flag, 0.22, 0.0)
        - np.where(total_latency > 2500, 0.08, 0.0)
    )
    solved_flag = rng.random(query_count) < clip_probability(solved_prob)
    reask_prob = clip_probability(0.24 - np.where(solved_flag, 0.15, -0.12) + np.where(total_latency > 2500, 0.04, 0.0))
    reask_flag = rng.random(query_count) < reask_prob
    feedback_present = rng.random(query_count) < 0.86
    thumbs_prob = clip_probability(0.28 + np.where(solved_flag, 0.48, -0.10) - np.where(reask_flag, 0.18, 0.0))
    thumbs = rng.random(query_count) < thumbs_prob
    thumbs_with_nulls = pd.Series(thumbs, dtype="object").where(feedback_present, None)
    feedback = pd.DataFrame(
        {
            "query_id": queries["query_id"],
            "thumbs_up": thumbs_with_nulls,
            "solved_flag": solved_flag,
            "reask_within_10m": reask_flag,
            "manual_badcase_tag": None,
        }
    )
    return queries, retrieval, answer, feedback


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate simulated AI Q&A analytics data.")
    parser.add_argument("--queries", type=int, default=None, help="Number of query rows to generate.")
    parser.add_argument("--users", type=int, default=None, help="Number of users to generate.")
    parser.add_argument("--seed", type=int, default=None, help="Random seed.")
    parser.add_argument("--config", default=str(ROOT / "config.yaml"), help="Config YAML path.")
    args = parser.parse_args()

    config = load_config(args.config)
    query_count = args.queries if args.queries is not None else int(config["query_count"])
    user_count = args.users if args.users is not None else int(config["user_count"])
    seed = args.seed if args.seed is not None else int(config["random_seed"])
    exp_name = str(config.get("experiment_name", EXP_NAME))

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(seed)
    Faker.seed(seed)

    users = make_users(rng, user_count)
    assignments = make_assignments(rng, users, exp_name)
    queries, retrieval, answer, feedback = make_queries(rng, users, assignments, query_count)

    outputs = {
        "dim_user.csv": users,
        "fact_query.csv": queries,
        "fact_retrieval.csv": retrieval,
        "fact_answer.csv": answer,
        "fact_feedback.csv": feedback,
        "fact_experiment_assignment.csv": assignments,
    }
    for filename, frame in outputs.items():
        frame.to_csv(RAW_DIR / filename, index=False, encoding="utf-8")
        print(f"Wrote {filename}: {len(frame):,} rows")


if __name__ == "__main__":
    main()
