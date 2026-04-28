# v2 Metrics Spec

## Traffic Layer

- `sessions`: count distinct `session_id`.
- `queries`: count distinct `query_id`.
- `avg_queries_per_session`: queries / sessions.
- `dataset_source distribution`: sample counts by dataset source.

## Experience Layer

- `first_answer_latency_ms`: first answer latency when product logs exist.
- `retrieval_latency_ms`: offline retriever runtime proxy.
- `generation_latency_ms`: generation or public-output evaluation runtime proxy.
- `refusal_rate`: refusal or empty answer count / generated answer count.
- `regenerate_rate`: regenerate events / queries.
- `followup_rate`: followup events / queries.

## Quality Layer

- `retrieval_hit@1`: positive context rank = 1.
- `retrieval_hit@3`: positive context rank <= 3.
- `MRR`: mean reciprocal rank of positive context.
- `context_precision`: relevant contexts in retrieved top_k / top_k.
- `context_recall`: whether positive context is retrieved.
- `response_relevancy`: lexical/proxy relevance for public output.
- `faithfulness`: proxy score based on public labels and context overlap.
- `groundedness`: proxy score based on calibrated public RAGTruth hallucination labels.
- `hallucination_rate`: rows where parsed `evident_conflict > 0` or `baseless_info > 0` / evaluated RAGTruth rows.
- `tool_call_success_rate`: schema only in v2 MVP.

RAGTruth labels are parsed as JSON before scoring. Field names such as `evident_conflict` are not treated as positive evidence by themselves; only their numeric values are used. Non-JSON labels fall back to an `experimental_proxy` status and should be audited before being used as serious evaluation evidence.

## Offline A/B Metrics

The v2 MVP uses `sample_id` as the offline randomization unit because public benchmark rows are samples, not users. A/B outputs compare:

- retrieval metrics: `hit_at_3`, `mrr`, `context_recall`, retrieval latency.
- RAGTruth dataset evaluation metrics: `faithfulness`, `groundedness`, `hallucination_rate`, generation latency.
- guardrails: latency and `bad_case_rate`.

Each A/B output row reports group A value, group B value, absolute difference, and relative uplift where applicable. DuReader retrieval A/B is the strategy comparison in the default path. RAGTruth public-output evaluation is a calibrated dataset-level benchmark and should not be interpreted as generation strategy uplift unless optional or future real generation outputs are explicitly connected.

`eval_run_registry.csv` records one row per experiment group per successful v2 realdata run. It tracks config, dataset version, evaluator version, seed, strategy parameters, and core metrics so strategy changes can be compared across runs. `avg_latency_ms` is the sum of `avg_retrieval_latency_ms` and `avg_generation_latency_ms`.

## Optional Generation

Optional mock-compatible generation is disabled by default. When enabled, it writes `answer_returned` and `evaluator_done` rows to `raw_events`, stores independent rows in `fact_optional_generation`, and exports `generation_samples.csv`, `llm_eval_metrics.csv`, `optional_generation_events.csv`, and `optional_generation_fact.csv`. These outputs validate the optional event/fact write path, not real LLM quality.

## Bad Case Taxonomy

Bad case labels are mutually exclusive. The first matched label in `v2_realdata/config.yaml` `badcase_priority_order` becomes the final label.

- `retrieval_miss`: the positive/reference context is not retrieved in the configured top-k window.
- `low_context_recall`: the retrieved context recall proxy is below the configured threshold.
- `hallucination_conflict`: public hallucination labels indicate conflict with the supplied context.
- `baseless_information`: public hallucination labels indicate unsupported or baseless answer content.
- `low_relevance`: response relevance proxy falls below the configured threshold.
- `high_latency`: retrieval or generation latency exceeds the configured threshold.
- `refusal_or_no_answer`: the output is empty or behaves like a refusal/no-answer response.

Rule-based taxonomy is used to make the workbench reproducible and explainable. It should be treated as an evaluation scaffold; production bad case labels should be calibrated with human review and domain-specific evaluator prompts.

`badcase_examples_detailed.csv` supports sample-level diagnosis in the dashboard. It includes query, retrieved context, reference context, output, primary tag, evaluator score, hallucination label, latency, dataset source, and experiment group.

## Growth Layer

Without real user logs, v2 keeps retention schema only. It does not output next-day retention or 7-day retention claims. If real trial logs are added later, retention can be computed on user identity and calendar-day activity.
