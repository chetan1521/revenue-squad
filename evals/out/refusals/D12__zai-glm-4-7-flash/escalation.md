# Escalation: D12__zai-glm-4-7-flash was NOT published

| | |
|---|---|
| **Month** | 2024-01 |
| **Label** | D12__zai-glm-4-7-flash |
| **Status** | **REFUSED** |
| **Run ID** | `D12__zai-glm-4-7-flash_20261212T123804_a0f944` |
| **Model** | `zai.glm-4.7-flash` |
| **Build attempts** | 0 |
| **Model calls / tokens / cost** | 1 / 597 / $0.0001 |


## Why

**Category:** `drift_stop` (step `profile`)

Drift that can't be safely handled: F1 required column 'tip_amount' missing; unrecognised columns present: ['tolls_v2']


## Blocking Drift Findings

| id | kind | column | detail |
|---|---|---|---|
| F1 | schema_missing | tip_amount | proposal did not map the column: [l1] The candidate 'tolls_v2' has a mean of 0.527, which does not match the required 'tip_amount' mean of 3.33587. |


## What a Human Must Decide

- Identify which column now carries this data (or confirm it was removed). Then add the mapping to the contract or have the source fixed.


## Evidence

Trace: `runs/D12__zai-glm-4-7-flash_20261212T123804_a0f944/trace.jsonl`. Causal chain: `python -m squad trace why D12__zai-glm-4-7-flash_20261212T123804_a0f944`.
