# Escalation: R2025__us-meta-llama4-scout-17b-instruct-v1-0 was NOT published

| | |
|---|---|
| **Month** | 2025-01 |
| **Label** | R2025__us-meta-llama4-scout-17b-instruct-v1-0 |
| **Status** | **REFUSED** |
| **Run ID** | `R2025__us-meta-llama4-scout-17b-instruct-v1-0_20261212T124524_9af277` |
| **Model** | `us.meta.llama4-scout-17b-instruct-v1:0` |
| **Build attempts** | 0 |
| **Model calls / tokens / cost** | 3 / 1171 / $0.0003 |


## Why

**Category:** `invalid_model_output` (step `profile`)

profiler/drift_analysis (prompt 18923bca58f0): invalid output after 2 attempt(s): no JSON object found in the reply


## What a Human Must Decide

- The model returned unusable output. Re-run, or use a different model (--model).


## Evidence

Trace: `runs/R2025__us-meta-llama4-scout-17b-instruct-v1-0_20261212T124524_9af277/trace.jsonl`. Causal chain: `python -m squad trace why R2025__us-meta-llama4-scout-17b-instruct-v1-0_20261212T124524_9af277`.
