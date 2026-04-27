from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st


ROOT = Path(__file__).resolve().parents[1]
MART_DIR = ROOT / "data" / "mart"


st.set_page_config(page_title="AI Q&A Analytics", layout="wide")


def file_signature(name: str) -> tuple[int, int]:
    path = MART_DIR / name
    if not path.exists():
        return 0, 0
    stat = path.stat()
    return stat.st_mtime_ns, stat.st_size


@st.cache_data
def load_csv_cached(name: str, mtime_ns: int, size: int) -> pd.DataFrame:
    _ = (mtime_ns, size)
    path = MART_DIR / name
    if not path.exists():
        return pd.DataFrame()
    return pd.read_csv(path)


@st.cache_data
def load_json_cached(name: str, mtime_ns: int, size: int) -> dict:
    _ = (mtime_ns, size)
    path = MART_DIR / name
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def load_csv(name: str) -> pd.DataFrame:
    return load_csv_cached(name, *file_signature(name))


def load_json(name: str) -> dict:
    return load_json_cached(name, *file_signature(name))


def require_data(*frames: pd.DataFrame) -> bool:
    if any(frame.empty for frame in frames):
        st.warning("Missing mart outputs. Run the full pipeline first.")
        st.code("python run_all.py")
        return False
    return True


def value(row: pd.Series, column: str, default: float = 0.0) -> float:
    if column not in row.index or pd.isna(row[column]):
        return default
    return float(row[column])


def metric_row(frame: pd.DataFrame, metric: str) -> pd.Series | None:
    if frame.empty or "metric" not in frame.columns:
        return None
    matched = frame.loc[frame["metric"] == metric]
    if matched.empty:
        return None
    return matched.iloc[0]


overall = load_csv("overall_metrics.csv")
intent_metrics = load_csv("intent_metrics.csv")
channel_metrics = load_csv("channel_metrics.csv")
badcase_distribution = load_csv("badcase_distribution.csv")
ab_query_metrics = load_csv("ab_query_metrics.csv")
ab_user_metrics = load_csv("ab_user_metrics.csv")
ab_guardrail_metrics = load_csv("ab_guardrail_metrics.csv")
ab_summary = load_json("ab_summary.json")

st.title("AI Q&A Product Analytics and Experiment Evaluation")

page = st.sidebar.radio("Page", ["Overview", "Intent Analysis", "A/B Test", "Bad Case Analysis"])

if page == "Overview":
    if require_data(overall, channel_metrics):
        row = overall.iloc[0]
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("solved_rate", f"{value(row, 'solved_rate'):.1%}")
        c2.metric("feedback_rate", f"{value(row, 'feedback_rate'):.1%}")
        c3.metric("satisfaction_rate", f"{value(row, 'satisfaction_rate'):.1%}")
        c4.metric("p90_latency_ms", f"{value(row, 'p90_latency_ms'):.0f}")

        c5, c6, c7, c8 = st.columns(4)
        c5.metric("retrieval_hit_rate", f"{value(row, 'retrieval_hit_rate'):.1%}")
        c6.metric("answer_success_rate", f"{value(row, 'answer_success_rate'):.1%}")
        c7.metric("bad_case_rate", f"{value(row, 'bad_case_rate'):.1%}")
        c8.metric("query_count", f"{int(value(row, 'query_count')):,}")

        fig = px.bar(
            channel_metrics,
            x="channel",
            y="solved_rate",
            color="channel",
            text=channel_metrics["solved_rate"].map(lambda item: f"{item:.1%}"),
            title="Solved rate by channel",
        )
        fig.update_layout(showlegend=False, yaxis_tickformat=".0%")
        st.plotly_chart(fig, use_container_width=True)
        st.dataframe(overall, use_container_width=True)

elif page == "Intent Analysis":
    if require_data(intent_metrics):
        sorted_intent = intent_metrics.sort_values("solved_rate")
        fig = px.bar(
            sorted_intent,
            x="intent",
            y="solved_rate",
            color="bad_case_rate",
            text=sorted_intent["solved_rate"].map(lambda item: f"{item:.1%}"),
            title="Solved rate and bad case rate by intent",
            color_continuous_scale="RdYlGn_r",
        )
        fig.update_layout(yaxis_tickformat=".0%")
        st.plotly_chart(fig, use_container_width=True)

        hover_columns = [column for column in ["feedback_rate", "bad_case_rate", "p90_latency_ms"] if column in intent_metrics.columns]
        fig2 = px.scatter(
            intent_metrics,
            x="retrieval_hit_rate",
            y="solved_rate",
            size="query_count",
            color="intent",
            hover_data=hover_columns,
            title="Retrieval hit rate vs solved rate",
        )
        fig2.update_layout(xaxis_tickformat=".0%", yaxis_tickformat=".0%")
        st.plotly_chart(fig2, use_container_width=True)
        st.dataframe(intent_metrics, use_container_width=True)

elif page == "A/B Test":
    if require_data(ab_query_metrics, ab_user_metrics, ab_guardrail_metrics):
        primary = metric_row(ab_query_metrics, "solved_rate")
        sensitivity = metric_row(ab_user_metrics, "solved_rate")
        c1, c2, c3, c4 = st.columns(4)
        if primary is not None:
            c1.metric("query-level uplift", f"{value(primary, 'absolute_diff'):.2%}")
            c2.metric("query-level p-value", f"{value(primary, 'p_value'):.4f}")
        if sensitivity is not None:
            c3.metric("user-level uplift", f"{value(sensitivity, 'absolute_diff'):.2%}")
        c4.metric("guardrail", ab_summary.get("overall_guardrail_status", "unknown"))

        selected_metrics = ["solved_rate", "feedback_rate", "satisfaction_rate", "bad_case_rate"]
        available_metrics = ab_query_metrics.loc[
            ab_query_metrics["metric"].isin(selected_metrics),
            ["metric", "group_a_value", "group_b_value"],
        ]
        melted = available_metrics.melt(id_vars="metric", var_name="group", value_name="value")
        melted["group"] = melted["group"].map({"group_a_value": "A", "group_b_value": "B"})
        fig = px.bar(melted, x="metric", y="value", color="group", barmode="group", title="Query-level A/B metrics")
        fig.update_layout(yaxis_tickformat=".0%")
        st.plotly_chart(fig, use_container_width=True)

        latency = ab_guardrail_metrics.loc[ab_guardrail_metrics["metric"] == "p90_latency_ms"]
        if not latency.empty:
            latency_melted = latency[["group_a_value", "group_b_value"]].melt(var_name="group", value_name="value")
            latency_melted["group"] = latency_melted["group"].map({"group_a_value": "A", "group_b_value": "B"})
            fig2 = px.bar(latency_melted, x="group", y="value", color="group", text="value", title="p90 latency guardrail")
            fig2.update_layout(showlegend=False)
            st.plotly_chart(fig2, use_container_width=True)

        st.subheader("Query-level results")
        st.dataframe(ab_query_metrics, use_container_width=True)
        st.subheader("User-level sensitivity")
        st.dataframe(ab_user_metrics, use_container_width=True)
        st.subheader("Guardrails")
        st.dataframe(ab_guardrail_metrics, use_container_width=True)

elif page == "Bad Case Analysis":
    if require_data(badcase_distribution):
        filtered = badcase_distribution[badcase_distribution["badcase_tag"] != "not_badcase"].copy()
        if filtered.empty:
            st.info("No bad cases were detected in the current sample.")
        else:
            fig = px.pie(
                filtered,
                names="badcase_tag",
                values="query_count",
                title="Bad case distribution",
                hole=0.35,
            )
            st.plotly_chart(fig, use_container_width=True)

            fig2 = px.bar(
                filtered.sort_values("query_count", ascending=False),
                x="badcase_tag",
                y="query_count",
                color="solved_rate",
                title="Bad case volume and solved_rate",
                color_continuous_scale="RdYlGn",
            )
            st.plotly_chart(fig2, use_container_width=True)
        st.dataframe(badcase_distribution, use_container_width=True)
