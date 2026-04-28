# AI Product Analytics & RAG Evaluation Workbench

This repository contains two portfolio-ready tracks:

- **v1 synthetic baseline**: AI Q&A product analytics demo built from synthetic logs.
- **v2 real-data workbench**: public-data RAG evaluation workbench using DuReader and RAGTruth.

The v2 goal is to demonstrate event instrumentation, metric design, retrieval evaluation, calibrated groundedness/hallucination analysis, offline A/B experiments, bad case taxonomy, run registry tracking, and Streamlit dashboard delivery for AI product / Data for AI roles.

This project does not claim real DAU, retention, or production user behavior unless real user logs are added. Public benchmark samples are treated as offline evaluation data.

## What This Project Is / Is Not

This project is:

- an offline AI product analytics and RAG evaluation workbench using public benchmark datasets and replayed events.
- a portfolio project for AI product analytics, LLM evaluation, and Data for AI roles.

This project is not:

- a live production monitoring system.
- a real DAU, retention, or user growth analysis.
- a production RAG service or LLMOps platform.

## Data Sources

- [`sentence-transformers/dureader`](https://huggingface.co/datasets/sentence-transformers/dureader): Chinese retrieval benchmark using `anchor`, `positive`, `negative`.
- [`wandb/RAGTruth-processed`](https://huggingface.co/datasets/wandb/RAGTruth-processed): RAG groundedness / hallucination benchmark using query/context/output/label-style fields.
- [UltraFeedback](https://huggingface.co/datasets/openbmb/UltraFeedback): documented as v2.1 optional; not included in v2 MVP metrics.

See `v2_realdata/docs/data_sources.md` for source notes, usage, fields, and limitations.

## System Architecture

```text
Public HF datasets
  -> v2_realdata/scripts/ingest_datasets.py
  -> DuckDB warehouse
  -> offline retrieval strategies A/B
  -> groundedness / hallucination evaluators
  -> bad case taxonomy
  -> SQL-style marts and CSV outputs
  -> Streamlit dashboard
```

## Event Flow

v2 replays public benchmark samples into offline event logs:

- `session_start`
- `query_submit`
- `retrieval_done`
- `answer_returned`
- `evaluator_done`
- `session_end`

The event schema is documented in `v2_realdata/docs/event_schema.md`.
Tool-call, feedback, regenerate, and follow-up events are documented as schema extensions and become active when agent/tool logs or live-user logs are connected.

## Key Findings from Default v2 Run

Default config ingests 1,000 DuReader samples and 1,000 RAGTruth samples.

- DuReader retrieval: B improves hit@3 from `0.895` to `0.923`, absolute diff `+2.8pp`.
- DuReader retrieval: B improves MRR from `0.863` to `0.892`.
- Guardrail trade-off: B raises average retrieval latency in the local runtime proxy because it uses a wider top-k / rerank path. Exact latency varies by machine.
- RAGTruth evaluation: v2.1 calibrates processed JSON labels by reading `evident_conflict` and `baseless_info` values instead of matching label field names as text. The default sampled hallucination_rate is about `0.296`, and remains an offline benchmark metric rather than a business KPI.
- The largest current bad case bucket is `retrieval_miss`, but this is a coverage/taxonomy artifact: most RAGTruth rows are evaluated for groundedness and do not run through the DuReader retrieval benchmark. It should not be read as a real product defect conclusion.

## Run v2 Real-Data Workbench

```powershell
python -m pip install -r requirements.txt
python run_all.py --mode realdata
streamlit run v2_realdata\dashboard\app.py
```

The root default is v2:

```powershell
python run_all.py
```

Run the v1 synthetic baseline explicitly:

```powershell
python run_all.py --mode synthetic
streamlit run dashboard\app.py
```

Optional small-sample mock-compatible generation is disabled by default. It can be used to validate the `answer_returned` / `evaluator_done` flow without requiring a paid API key:

```powershell
python run_all.py --mode realdata --enable-llm-generation --sample-limit 100
```

When enabled, this path writes optional `answer_returned` / `evaluator_done` rows into `raw_events` and exports an independent optional generation fact mart. It does not replace the default public-output RAGTruth evaluation.

## Reproducibility

- Tested with Python `3.12`; Python `3.10+` is recommended.
- First run requires network access to Hugging Face datasets.
- v2 config lives in `v2_realdata/config.yaml`.
- Default sample limits are 1,000 DuReader rows and 1,000 RAGTruth rows.
- Default seed is fixed at `42`.
- Generated artifacts, including raw/mart data, are ignored by git and can be rebuilt with `python run_all.py --mode realdata`.
- Validate with `python v2_realdata\scripts\validate_outputs.py` and `pytest -q`.

## Evaluation Run Registry

`v2_realdata/data/mart/eval_run_registry.csv` records each successful v2 realdata run by `run_id`, dataset version, sample limit, retriever, top_k, reranker flag, prompt policy, evaluator version, seed, and core metrics. `avg_latency_ms` is defined as `avg_retrieval_latency_ms + avg_generation_latency_ms`. The registry is a lightweight way to compare strategy and evaluator changes across offline runs, not a production experiment tracking system.

## Assumptions

- v2 uses public evaluation datasets, not live product telemetry.
- Offline randomization uses `sample_id`, not `user_id`.
- No LLM API is required for the default path; RAGTruth public outputs are evaluated directly.
- Growth and retention metrics stay schema-only until real user logs are connected.

## Core v2 Outputs

- `v2_realdata/data/mart/rag_eval_workbench.duckdb`
- `v2_realdata/data/mart/dataset_coverage.csv`
- `v2_realdata/data/mart/retrieval_metrics.csv`
- `v2_realdata/data/mart/evaluation_metrics.csv`
- `v2_realdata/data/mart/badcase_distribution.csv`
- `v2_realdata/data/mart/badcase_examples_detailed.csv`
- `v2_realdata/data/mart/ragtruth_label_audit_samples.csv`
- `v2_realdata/data/mart/eval_run_registry.csv`
- `v2_realdata/data/mart/generation_samples.csv` when optional generation is enabled
- `v2_realdata/data/mart/llm_eval_metrics.csv` when optional generation is enabled
- `v2_realdata/data/mart/optional_generation_events.csv` when optional generation is enabled
- `v2_realdata/data/mart/optional_generation_fact.csv` when optional generation is enabled
- `v2_realdata/data/mart/ab_retrieval_metrics.csv`
- `v2_realdata/data/mart/ab_generation_metrics.csv`
- `v2_realdata/data/mart/ab_eval_metrics.csv`
- `v2_realdata/data/mart/ab_guardrail_metrics.csv`
- `v2_realdata/data/mart/ab_summary.json`

## Demo Assets

![v2 retrieval ab](v2_realdata/docs/assets/v2_retrieval_ab.png)

![v2 groundedness eval](v2_realdata/docs/assets/v2_groundedness_eval.png)

![v2 badcase distribution](v2_realdata/docs/assets/v2_badcase_distribution.png)

![v2 badcase explorer](v2_realdata/docs/assets/v2_badcase_explorer.png)

## Metrics

v2 metrics are grouped into:

- Traffic: sessions, queries, avg_queries_per_session, dataset distribution.
- Experience: retrieval latency, generation latency, refusal/regenerate/followup schema.
- Quality: hit@1, hit@3, MRR, context precision/recall, faithfulness, groundedness, hallucination_rate.
- Growth: schema only unless real user logs are connected.

See `v2_realdata/docs/metrics_spec.md`.

## Limitations

- Public datasets are not product logs.
- RAGTruth label parsing is calibrated for the processed JSON fields used by the current dataset sample, but still depends on public benchmark labels rather than business review.
- No LLM API is required by default; generation uses public dataset outputs.
- Optional small-sample generation uses a deterministic mock-compatible provider and validates only the optional event/fact write path unless a real provider is added later.
- No fake retention or DAU claims are produced.
- The v2 dashboard is an offline workbench, not a production monitoring service.

## Interview Relevance

This project targets Coze, Moonshot/Kimi, Tencent WXG, Feishu evaluation, and Data for AI style roles by showing:

- event schema design for AI product analytics
- local DuckDB analytical modeling
- Chinese retrieval evaluation with DuReader
- groundedness / hallucination evaluation with RAGTruth
- offline A/B comparison by `sample_id`
- bad case taxonomy and dashboard explanation
- evaluator calibration and run registry tracking

See `v2_realdata/docs/interview_defense.md`.
