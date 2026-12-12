# Escalation: D12__qwen-qwen3-32b-v1-0 was NOT published

| | |
|---|---|
| **Month** | 2024-01 |
| **Label** | D12__qwen-qwen3-32b-v1-0 |
| **Status** | **REFUSED** |
| **Run ID** | `D12__qwen-qwen3-32b-v1-0_20261212T124508_a0f944` |
| **Model** | `qwen.qwen3-32b-v1:0` |
| **Build attempts** | 0 |
| **Model calls / tokens / cost** | 1 / 596 / $0.0001 |


## Why

**Category:** `drift_stop` (step `profile`)

Drift that can't be safely handled: F1 required column 'tip_amount' missing; unrecognised columns present: ['tolls_v2']


## Blocking Drift Findings

| id | kind | column | detail |
|---|---|---|---|
| F1 | schema_missing | tip_amount | proposal did not map the column: [l1] The missing 'tip_amount' column cannot be mapped to 'tolls_v2' as their means and ranges differ significantly. |


## What a Human Must Decide

- Identify which column now carries this data (or confirm it was removed). Then add the mapping to the contract or have the source fixed.


## Evidence

Trace: `runs/D12__qwen-qwen3-32b-v1-0_20261212T124508_a0f944/trace.jsonl`. Causal chain: `python -m squad trace why D12__qwen-qwen3-32b-v1-0_20261212T124508_a0f944`.
