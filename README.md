# AI Product Analytics & RAG Evaluation Workbench

## Project Overview

This repository is a single real-data AI Product Analytics & RAG Evaluation Workbench. It uses public benchmark datasets and replayed offline events to demonstrate retrieval evaluation, groundedness and hallucination evaluation, bad case diagnosis, an evaluation run registry, and a Streamlit dashboard.

The workbench focuses on portfolio-ready AI product analytics, LLM evaluation, and Data for AI workflows. It does not claim real DAU, retention, production growth, or online user behavior.

## What This Project Is / Is Not

This project is:

- an offline AI product analytics and RAG evaluation workbench.
- a portfolio project for AI product analytics, LLM evaluation, and Data for AI roles.
- a reproducible DuckDB + Python pipeline using public benchmark data and replayed events.

This project is not:

- a live production monitoring system.
- a real DAU, retention, or user growth analysis.
- a production RAG service or LLMOps platform.

## Data Sources

- [`sentence-transformers/dureader`](https://huggingface.co/datasets/sentence-transformers/dureader): Chinese retrieval benchmark using `anchor`, `positive`, and `negative`.
- [`wandb/RAGTruth-processed`](https://huggingface.co/datasets/wandb/RAGTruth-processed): RAG groundedness / hallucination benchmark using public context, output, and processed label fields.
- [UltraFeedback](https://huggingface.co/datasets/openbmb/UltraFeedback): optional future extension; not part of the current main pipeline.

See `docs/data_sources.md` for source notes, fields, usage, and limitations.

## System Architecture

```text
Public HF datasets
  -> scripts/ingest_datasets.py
  -> DuckDB warehouse
  -> offline retrieval strategies A/B
  -> calibrated groundedness / hallucination evaluators
  -> bad case taxonomy and explorer
  -> SQL-style marts and CSV outputs
  -> Streamlit dashboard
```

## Key Findings

Default config ingests 1,000 DuReader samples and 1,000 RAGTruth samples.

- DuReader retrieval: B improves hit@3 from `0.895` to `0.923`, absolute diff `+2.8pp`.
- DuReader retrieval: B improves MRR from `0.863` to `0.892`.
- RAGTruth evaluation: processed JSON labels are calibrated by reading `evident_conflict` and `baseless_info` values instead of matching label field names as text. The default sampled hallucination_rate is about `0.296`.
- Bad Case Explorer exposes query, retrieved context, reference context, output, label, score, latency, dataset source, and experiment group for sample-level diagnosis.
- Optional mock generation validates the optional event/fact-table write path only; it is not a real LLM quality result.

## Quickstart

```powershell
python -m pip install -r requirements.txt
python run_all.py
pytest -q
streamlit run dashboard\app.py
```

Optional mock-compatible generation:

```powershell
python run_all.py --enable-llm-generation --sample-limit 100
```

Optional generation artifacts only exist after running `python run_all.py --enable-llm-generation --sample-limit 100`. The default pipeline does not guarantee `generation_samples.csv`, `llm_eval_metrics.csv`, `optional_generation_events.csv`, or `optional_generation_fact.csv`.

`--mode realdata` is accepted as a compatibility alias. Legacy removed modes intentionally fail with a clear error.

## Reproducibility

- Tested with Python `3.12`; Python `3.10+` is recommended.
- First run requires network access to Hugging Face datasets.
- Config lives in `config.yaml`.
- Default sample limits are 1,000 DuReader rows and 1,000 RAGTruth rows.
- Default seed is fixed at `42`.
- Generated artifacts under `data/` are ignored by git and can be rebuilt with `python run_all.py`.
- Validate with `python scripts\validate_outputs.py` and `pytest -q`.

## Event Flow

The workbench replays public benchmark samples into offline events:

- `session_start`
- `query_submit`
- `retrieval_done`
- `answer_returned`
- `evaluator_done`
- `session_end`

Tool-call, feedback, regenerate, and follow-up events are documented as schema extensions and become active when agent/tool logs or live-user logs are connected. See `docs/event_schema.md`.

## Evaluation Run Registry

`data/mart/eval_run_registry.csv` records each successful run by `run_id`, dataset version, sample limit, retriever, top_k, reranker flag, prompt policy, evaluator version, seed, and core metrics. `avg_latency_ms` is defined as `avg_retrieval_latency_ms + avg_generation_latency_ms`. The registry is a lightweight offline evaluation tracking layer, not a production experiment system.

## Core Outputs

- `data/mart/rag_eval_workbench.duckdb`
- `data/mart/dataset_coverage.csv`
- `data/mart/retrieval_metrics.csv`
- `data/mart/evaluation_metrics.csv`
- `data/mart/badcase_distribution.csv`
- `data/mart/badcase_examples_detailed.csv`
- `data/mart/ragtruth_label_audit_samples.csv`
- `data/mart/eval_run_registry.csv`
- `data/mart/ab_retrieval_metrics.csv`
- `data/mart/ab_generation_metrics.csv`
- `data/mart/ab_eval_metrics.csv`
- `data/mart/ab_guardrail_metrics.csv`
- `data/mart/ab_summary.json`
- `data/mart/generation_samples.csv` when optional generation is enabled
- `data/mart/llm_eval_metrics.csv` when optional generation is enabled
- `data/mart/optional_generation_events.csv` when optional generation is enabled
- `data/mart/optional_generation_fact.csv` when optional generation is enabled

## Demo Assets

![retrieval ab](docs/assets/v2_retrieval_ab.png)

![groundedness eval](docs/assets/v2_groundedness_eval.png)

![badcase distribution](docs/assets/v2_badcase_distribution.png)

![badcase explorer](docs/assets/v2_badcase_explorer.png)

## Metrics

Metrics are grouped into:

- Traffic: sessions, queries, avg_queries_per_session, dataset distribution.
- Experience: retrieval latency, generation latency, refusal/regenerate/followup schema.
- Quality: hit@1, hit@3, MRR, context precision/recall, faithfulness, groundedness, hallucination_rate.
- Growth: schema only unless real user logs are connected.

See `docs/metrics_spec.md`.

## Limitations

- Public datasets are not product logs.
- RAGTruth label parsing is calibrated for the processed JSON fields used by the current dataset sample, but still depends on public benchmark labels rather than business review.
- No LLM API is required by default; generation uses public dataset outputs.
- Optional small-sample generation uses a deterministic mock-compatible provider and validates only the optional event/fact write path unless a real provider is added later.
- No fake retention or DAU claims are produced.
- The dashboard is an offline workbench, not a production monitoring service.

## Interview Relevance

This project targets Coze, Moonshot/Kimi, Tencent WXG, Feishu evaluation, and Data for AI style roles by showing:

- event schema design for AI product analytics
- local DuckDB analytical modeling
- Chinese retrieval evaluation with DuReader
- groundedness / hallucination evaluation with RAGTruth
- offline A/B comparison by `sample_id`
- bad case taxonomy and dashboard explanation
- evaluator calibration and run registry tracking

See `docs/interview_defense.md`.
