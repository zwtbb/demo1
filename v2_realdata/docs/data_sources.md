# Data Sources

## sentence-transformers/dureader

- Source: https://huggingface.co/datasets/sentence-transformers/dureader
- Usage in v2: Chinese retrieval benchmark.
- Fields used: `anchor`, `positive`, `negative`.
- Default sample size: 1,000 rows from `triplet-all/train`.
- License / usage note: follow the Hugging Face dataset card; if license is not explicitly provided, treat as not specified and use only for portfolio/demo evaluation.
- Limitation: triplets are public benchmark samples, not real product traffic or user logs.

## wandb/RAGTruth-processed

- Source: https://huggingface.co/datasets/wandb/RAGTruth-processed
- Usage in v2: hallucination, groundedness, bad case evaluation.
- Fields used where available: query/question, context, output, hallucination labels, quality.
- Default sample size: 1,000 rows.
- License / usage note: follow the Hugging Face dataset card and original RAGTruth terms.
- Limitation: public evaluation labels are not product user feedback; they support evaluation methodology, not business conclusions.

## UltraFeedback

- Status: v2.1 optional.
- Current implementation: documented as a future ingest stub only.
- Reason: v2 MVP focuses on DuReader retrieval and RAGTruth groundedness; forcing UltraFeedback into the main flow would add scope without improving the core RAG workbench story.
