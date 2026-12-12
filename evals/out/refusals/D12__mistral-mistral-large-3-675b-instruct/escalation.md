# Escalation: D12__mistral-mistral-large-3-675b-instruct was NOT published

| | |
|---|---|
| **Month** | 2024-01 |
| **Label** | D12__mistral-mistral-large-3-675b-instruct |
| **Status** | **REFUSED** |
| **Run ID** | `D12__mistral-mistral-large-3-675b-instruct_20261212T124801_a0f944` |
| **Model** | `mistral.mistral-large-3-675b-instruct` |
| **Build attempts** | 0 |
| **Model calls / tokens / cost** | 1 / 620 / $0.0004 |


## Why

**Category:** `drift_stop` (step `profile`)

Drift that can't be safely handled: F1 required column 'tip_amount' missing; unrecognised columns present: ['tolls_v2']


## Blocking Drift Findings

| id | kind | column | detail |
|---|---|---|---|
| F1 | schema_missing | tip_amount | proposal did not map the column: [l1] No candidate column matches the baseline type, null rate, and mean for 'tip_amount'. |


## What a Human Must Decide

- Identify which column now carries this data (or confirm it was removed). Then add the mapping to the contract or have the source fixed.


## Evidence

Trace: `runs/D12__mistral-mistral-large-3-675b-instruct_20261212T124801_a0f944/trace.jsonl`. Causal chain: `python -m squad trace why D12__mistral-mistral-large-3-675b-instruct_20261212T124801_a0f944`.
