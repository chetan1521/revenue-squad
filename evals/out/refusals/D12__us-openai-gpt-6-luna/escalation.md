# Escalation: D12__us-openai-gpt-6-luna was NOT published

| | |
|---|---|
| **Month** | 2024-01 |
| **Label** | D12__us-openai-gpt-6-luna |
| **Status** | **REFUSED** |
| **Run ID** | `D12__us-openai-gpt-6-luna_20261212T124126_a0f944` |
| **Model** | `us.openai.gpt-6-luna` |
| **Build attempts** | 0 |
| **Model calls / tokens / cost** | 1 / 599 / $0.0001 |


## Why

**Category:** `drift_stop` (step `profile`)

Drift that can't be safely handled: F1 required column 'tip_amount' missing; unrecognised columns present: ['tolls_v2']


## Blocking Drift Findings

| id | kind | column | detail |
|---|---|---|---|
| F1 | schema_missing | tip_amount | proposal did not map the column: [l1] The only candidate has a different mean from the missing column’s baseline, so it cannot be safely mapped. |


## What a Human Must Decide

- Identify which column now carries this data (or confirm it was removed). Then add the mapping to the contract or have the source fixed.


## Evidence

Trace: `runs/D12__us-openai-gpt-6-luna_20261212T124126_a0f944/trace.jsonl`. Causal chain: `python -m squad trace why D12__us-openai-gpt-6-luna_20261212T124126_a0f944`.
