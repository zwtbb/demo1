# v2 Interview Defense

## Why upgrade from synthetic data to public real-data benchmarks?

v1 proves the analytics loop can run end to end. v2 proves the same evaluation framework can ingest public benchmark data and evaluate real retrieval/groundedness samples. That makes the project closer to AI product analytics and LLM evaluation work, while still avoiding fake live-user conclusions.

## How are public datasets different from product logs?

Public datasets provide stable samples, contexts, outputs, and labels for offline evaluation. Product logs provide users, sessions, feedback, retention, and business context. In v2 I replay benchmark samples as offline evaluation events, but I do not claim DAU, retention, or user growth without real user logs.

## Why use DuReader for Chinese retrieval?

DuReader gives Chinese query and positive/negative context pairs, so it is suitable for hit@k, MRR, context recall, and retrieval bad case analysis. It also lets me show a Chinese RAG evaluation path, not only English QA.

## Why use RAGTruth for hallucination and groundedness?

RAGTruth provides RAG outputs with hallucination-related labels. In v2.1 I parse the processed label JSON directly, so `evident_conflict` and `baseless_info` values drive hallucination scoring instead of keyword matching over field names.

The default RAGTruth path evaluates public outputs as a calibrated benchmark. It is not used to claim that B has better generation quality, because no real B-generation output is produced in the default no-API pipeline.

## Why randomize offline experiments by sample_id?

The benchmark records are samples, not users. Randomizing by `sample_id` is honest for offline evaluation and avoids pretending that public benchmark data is real user traffic.

## Why keep a Bad Case Explorer?

Aggregate metrics explain whether a strategy moved. Sample-level bad cases explain why. The explorer lets an interviewer inspect query, context, output, label, score, latency, and bad case type in one place.

## What is the Evaluation Run Registry for?

The registry records strategy parameters, sample limits, evaluator version, seed, and core metrics for each successful run. It is a lightweight evaluation governance layer: enough to compare offline runs without turning the project into a full LLMOps platform.

## Why is optional generation mock-compatible and disabled by default?

Default reproducibility matters more than API dependency. The optional generation path writes mock-compatible answer_returned and evaluator_done events plus an independent optional generation fact mart on a small sample, but the main benchmark does not require paid API keys or online model calls.

## Which roles does this project target?

It fits AI product analytics, LLM evaluation, Data for AI, RAG evaluation, and AI application strategy roles. The project shows event schema design, DuckDB analytics modeling, retrieval metrics, hallucination calibration, A/B comparison, bad case diagnosis, and dashboard delivery.

## What is the next step for real online analytics?

Connect real `session_start`, `query_submit`, `retrieval_done`, `answer_returned`, `feedback`, `regenerate`, and `followup_query` events from a product. Then compute user/session-level satisfaction, retention, funnel, cohort, and guardrail metrics separately from public benchmark evaluation.
