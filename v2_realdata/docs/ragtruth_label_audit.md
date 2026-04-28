# RAGTruth Label Audit

## Why v2 Needed Calibration

The v2 MVP stored RAGTruth processed labels as strings such as:

```json
{"evident_conflict": 0, "baseless_info": 0}
```

The original parser used keyword matching over the full string. Because the field name `evident_conflict` contains the token `conflict`, every JSON label string was interpreted as hallucinated, including rows where both values were `0`. This caused the sampled `hallucination_rate` to appear as `1.0`.

## v2.1 Parsing Rule

v2.1 parses the label as JSON first:

- `evident_conflict > 0` means hallucination type `conflict`.
- `baseless_info > 0` means hallucination type `baseless`.
- both values equal to `0` means hallucination type `none`.
- if JSON parsing fails, the row is marked with `experimental_proxy` status and uses a conservative fallback.

When both `evident_conflict` and `baseless_info` are positive, `conflict` takes priority as the primary hallucination type. The binary hallucination flag remains positive.

## Audit Artifact

The pipeline exports `v2_realdata/data/mart/ragtruth_label_audit_samples.csv` with 50 deterministic debug samples. It includes:

- raw label string
- parsed hallucination flag
- parsed hallucination type
- parse status
- debug reason
- query, output, and context previews

This file is intended for evaluator QA and interview explanation. It is not a human annotation replacement.

## Interpretation Boundary

The calibrated `hallucination_rate` is an offline benchmark metric derived from public RAGTruth labels. It can support method demonstration and evaluator debugging, but it is not a live product hallucination rate or business KPI.
