# Escalation: D12__us-anthropic-claude-haiku-5-5 was NOT published

| | |
|---|---|
| **Month** | 2024-01 |
| **Label** | D12__us-anthropic-claude-haiku-5-5 |
| **Status** | **REFUSED** |
| **Run ID** | `D12__us-anthropic-claude-haiku-5-5_20261212T130143_a0f944` |
| **Model** | `us.anthropic.claude-haiku-5-5` |
| **Build attempts** | 0 |
| **Model calls / tokens / cost** | 1 / 982 / $0.0002 |


## Why

**Category:** `drift_stop` (step `profile`)

Drift that can't be safely handled: F1 required column 'tip_amount' missing; unrecognised columns present: ['tolls_v2']


## Blocking Drift Findings

| id | kind | column | detail |
|---|---|---|---|
| F1 | schema_missing | tip_amount | proposal did not map the column: [l1] The required column tip_amount is missing, and the only candidate tolls_v2 does not match its baseline (mean 0.527 vs 3.33 |


## What a Human Must Decide

- Identify which column now carries this data (or confirm it was removed). Then add the mapping to the contract or have the source fixed.


## Evidence

Trace: `runs/D12__us-anthropic-claude-haiku-5-5_20261212T130143_a0f944/trace.jsonl`. Causal chain: `python -m squad trace why D12__us-anthropic-claude-haiku-5-5_20261212T130143_a0f944`.
