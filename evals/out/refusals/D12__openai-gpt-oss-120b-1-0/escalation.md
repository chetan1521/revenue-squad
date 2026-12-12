# Escalation: D12__openai-gpt-oss-120b-1-0 was NOT published

| | |
|---|---|
| **Month** | 2024-01 |
| **Label** | D12__openai-gpt-oss-120b-1-0 |
| **Status** | **REFUSED** |
| **Run ID** | `D12__openai-gpt-oss-120b-1-0_20261212T124353_a0f944` |
| **Model** | `openai.gpt-oss-120b-1:0` |
| **Build attempts** | 0 |
| **Model calls / tokens / cost** | 1 / 777 / $0.0002 |


## Why

**Category:** `drift_stop` (step `profile`)

Drift that can't be safely handled: F1 required column 'tip_amount' missing; unrecognised columns present: ['tolls_v2']


## Blocking Drift Findings

| id | kind | column | detail |
|---|---|---|---|
| F1 | schema_missing | tip_amount | proposal did not map the column: [l1] No candidate matches required type, null rate, and mean for 'tip_amount', so the revenue cannot be trusted |


## What a Human Must Decide

- Identify which column now carries this data (or confirm it was removed). Then add the mapping to the contract or have the source fixed.


## Evidence

Trace: `runs/D12__openai-gpt-oss-120b-1-0_20261212T124353_a0f944/trace.jsonl`. Causal chain: `python -m squad trace why D12__openai-gpt-oss-120b-1-0_20261212T124353_a0f944`.
