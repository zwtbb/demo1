# v2 Offline Experiment Design

- Experiment name: `offline_rag_strategy_v2`
- Randomization unit: `sample_id`
- A group: char TF-IDF retriever, top_k=3, base prompt policy.
- B group: char TF-IDF + lightweight rerank, top_k=5, grounding constrained prompt policy.

The offline unit is `sample_id`, not `user_id`, because public benchmark samples are not real users. This avoids pretending that benchmark records are product accounts.

Primary retrieval metrics:

- hit@3
- MRR
- context_recall

Evaluation and guardrail metrics:

- faithfulness
- groundedness
- hallucination_rate
- latency
- bad_case_rate

Outputs:

- `ab_retrieval_metrics.csv`
- `ab_generation_metrics.csv`
- `ab_eval_metrics.csv`
- `ab_guardrail_metrics.csv`
- `ab_summary.json`
