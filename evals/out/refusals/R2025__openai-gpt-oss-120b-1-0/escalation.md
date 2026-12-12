# Escalation: R2025__openai-gpt-oss-120b-1-0 was NOT published

| | |
|---|---|
| **Month** | 2025-01 |
| **Label** | R2025__openai-gpt-oss-120b-1-0 |
| **Status** | **REFUSED** |
| **Run ID** | `R2025__openai-gpt-oss-120b-1-0_20261212T125622_9af277` |
| **Model** | `openai.gpt-oss-120b-1:0` |
| **Build attempts** | 1 |
| **Model calls / tokens / cost** | 4 / 4643 / $0.0017 |


## Why

**Category:** `review_rejected` (step `retry_gate`)

all deterministic checks passed but the model reviewer rejected the output: Queens shows an implausibly high average revenue per trip (~$56) compared to other boroughs, suggesting a possible grouping or allocation error.


## Failed Verification Checks (last attempt)

| check | expected | actual |
|---|---|---|
| llm_review | ACCEPT | REJECT |


## What a Human Must Decide

- Every reconciliation check passed; only the model reviewer objected. Read its concerns in the escalation: if they describe real data behaviour, re-run or publish manually; if they describe a real problem, add a deterministic check for it.


## Evidence

Trace: `runs/R2025__openai-gpt-oss-120b-1-0_20261212T125622_9af277/trace.jsonl`. Causal chain: `python -m squad trace why R2025__openai-gpt-oss-120b-1-0_20261212T125622_9af277`.
