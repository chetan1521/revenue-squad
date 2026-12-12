# Escalation: D12__amazon-nova-micro-v1-0 was NOT published

| | |
|---|---|
| **Month** | 2024-01 |
| **Label** | D12__amazon-nova-micro-v1-0 |
| **Status** | **REFUSED** |
| **Run ID** | `D12__amazon-nova-micro-v1-0_20261212T123529_a0f944` |
| **Model** | `amazon.nova-micro-v1:0` |
| **Build attempts** | 0 |
| **Model calls / tokens / cost** | 1 / 634 / $0.0000 |


## Why

**Category:** `drift_stop` (step `profile`)

Drift that can't be safely handled: F1 required column 'tip_amount' missing; unrecognised columns present: ['tolls_v2']


## Blocking Drift Findings

| id | kind | column | detail |
|---|---|---|---|
| F1 | schema_missing | tip_amount | proposal did not map the column: [l1] The missing 'tip_amount' column is critical for revenue calculations, and 'tolls_v2' does not match its baseline type, nul |


## What a Human Must Decide

- Identify which column now carries this data (or confirm it was removed). Then add the mapping to the contract or have the source fixed.


## Evidence

Trace: `runs/D12__amazon-nova-micro-v1-0_20261212T123529_a0f944/trace.jsonl`. Causal chain: `python -m squad trace why D12__amazon-nova-micro-v1-0_20261212T123529_a0f944`.
