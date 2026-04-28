from __future__ import annotations

import json
from pathlib import Path

import duckdb
import pandas as pd
import plotly.express as px
import streamlit as st


ROOT = Path(__file__).resolve().parents[2]
V2_ROOT = ROOT / "v2_realdata"
MART_DIR = V2_ROOT / "data" / "mart"
DB_PATH = MART_DIR / "rag_eval_workbench.duckdb"

st.set_page_config(page_title="RAG Evaluation Workbench", layout="wide")
st.title("AI Product Analytics & RAG Evaluation Workbench")


@st.cache_data
def load_csv(name: str) -> pd.DataFrame:
    path = MART_DIR / name
    if not path.exists():
        return pd.DataFrame()
    return pd.read_csv(path)


@st.cache_data
def load_table(table: str) -> pd.DataFrame:
    if not DB_PATH.exists():
        return pd.DataFrame()
    con = duckdb.connect(str(DB_PATH))
    frame = con.execute(f"SELECT * FROM {table}").fetchdf()
    con.close()
    return frame


coverage = load_csv("dataset_coverage.csv")
overview = load_csv("overview_metrics.csv")
retrieval = load_csv("retrieval_metrics.csv")
generation = load_csv("generation_metrics.csv")
evaluation = load_csv("evaluation_metrics.csv")
badcase = load_csv("badcase_distribution.csv")
badcase_detailed = load_csv("badcase_examples_detailed.csv")
ab_retrieval = load_csv("ab_retrieval_metrics.csv")
ab_eval = load_csv("ab_eval_metrics.csv")
guardrail = load_csv("ab_guardrail_metrics.csv")
samples = load_table("dim_dataset_sample")

dataset_options = sorted(samples["dataset_source"].dropna().unique().tolist()) if not samples.empty else []
group_options = ["A", "B"]
domain_options = sorted(samples["domain"].dropna().unique().tolist()) if not samples.empty else []
badcase_tag_options = (
    sorted(badcase_detailed["badcase_tag"].dropna().unique().tolist()) if not badcase_detailed.empty else []
)

with st.sidebar:
    st.header("Filters")
    selected_dataset = st.multiselect("dataset_source", dataset_options, default=dataset_options)
    selected_group = st.multiselect("experiment_group", group_options, default=group_options)
    selected_domain = st.multiselect("task_type/domain", domain_options, default=domain_options)
    selected_badcase_tag = st.multiselect("badcase_tag", badcase_tag_options, default=badcase_tag_options)

page = st.sidebar.radio(
    "Page",
    [
        "Overview",
        "Dataset Coverage",
        "Retrieval Evaluation",
        "Generation / Groundedness Evaluation",
        "A/B Experiment",
        "Bad Case Explorer",
    ],
)

if page == "Overview":
    if overview.empty:
        st.warning("Run `python run_all.py --mode realdata` first.")
    else:
        row = overview.iloc[0]
        c1, c2, c3 = st.columns(3)
        c1.metric("sessions", f"{int(row['sessions']):,}")
        c2.metric("queries", f"{int(row['queries']):,}")
        c3.metric("avg_queries_per_session", f"{row['avg_queries_per_session']:.2f}")
        st.dataframe(coverage, use_container_width=True)

elif page == "Dataset Coverage":
    if not coverage.empty:
        fig = px.bar(coverage, x="dataset_source", y="sample_count", color="task_type", title="Dataset coverage")
        st.plotly_chart(fig, use_container_width=True)
        st.dataframe(coverage, use_container_width=True)

elif page == "Retrieval Evaluation":
    if not retrieval.empty:
        filtered = retrieval[retrieval["experiment_group"].isin(selected_group)]
        fig = px.bar(
            filtered,
            x="experiment_group",
            y=["hit_at_1", "hit_at_3", "mrr"],
            barmode="group",
            title="Retrieval metrics by strategy",
        )
        st.plotly_chart(fig, use_container_width=True)
        st.dataframe(filtered, use_container_width=True)

elif page == "Generation / Groundedness Evaluation":
    if not evaluation.empty:
        filtered = evaluation[evaluation["experiment_group"].isin(selected_group)]
        fig = px.bar(
            filtered,
            x="experiment_group",
            y=["faithfulness", "groundedness", "hallucination_rate"],
            barmode="group",
            title="Groundedness metrics",
        )
        st.plotly_chart(fig, use_container_width=True)
        st.dataframe(filtered, use_container_width=True)
        st.subheader("Generation latency")
        st.dataframe(generation, use_container_width=True)

elif page == "A/B Experiment":
    col1, col2 = st.columns(2)
    with col1:
        st.subheader("Retrieval A/B")
        st.dataframe(ab_retrieval, use_container_width=True)
    with col2:
        st.subheader("Evaluation A/B")
        st.dataframe(ab_eval, use_container_width=True)
    st.subheader("Guardrails")
    st.dataframe(guardrail, use_container_width=True)

elif page == "Bad Case Explorer":
    if not badcase.empty:
        filtered = badcase[badcase["experiment_group"].isin(selected_group)]
        if selected_dataset:
            filtered = filtered[filtered["dataset_source"].isin(selected_dataset)]
        if selected_badcase_tag:
            filtered = filtered[filtered["badcase_tag"].isin(selected_badcase_tag)]
        fig = px.bar(filtered, x="badcase_tag", y="sample_count", color="experiment_group", barmode="group")
        st.plotly_chart(fig, use_container_width=True)
        st.dataframe(filtered, use_container_width=True)
        st.subheader("Examples")
        examples = badcase_detailed
        if not examples.empty:
            examples = examples[examples["experiment_group"].isin(selected_group)]
            if selected_dataset:
                examples = examples[examples["dataset_source"].isin(selected_dataset)]
            if selected_badcase_tag:
                examples = examples[examples["badcase_tag"].isin(selected_badcase_tag)]
            display_columns = [
                "sample_id",
                "query",
                "retrieved_context",
                "reference_context",
                "output",
                "badcase_tag",
                "evaluator_score",
                "hallucination_label",
                "latency_ms",
                "dataset_source",
                "experiment_group",
            ]
            st.dataframe(examples[display_columns].head(200), use_container_width=True)
