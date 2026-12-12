# Escalation: D8__us-anthropic-claude-haiku-5-5 was NOT published

| | |
|---|---|
| **Month** | 2024-01 |
| **Label** | D8__us-anthropic-claude-haiku-5-5 |
| **Status** | **REFUSED** |
| **Run ID** | `D8__us-anthropic-claude-haiku-5-5_20261212T130127_19d675` |
| **Model** | `us.anthropic.claude-haiku-5-5` |
| **Build attempts** | 0 |
| **Model calls / tokens / cost** | 1 / 644 / $0.0001 |


## Why

**Category:** `drift_stop` (step `profile`)

Drift that can't be safely handled: F1 296405 rows (10.00%) outside the target month exceed the threshold


## Blocking Drift Findings

| id | kind | column | detail |
|---|---|---|---|
| F1 | temporal | tpep_pickup_datetime | 296405 rows (10.00%) outside the target month exceed the threshold |


## What a Human Must Decide

- Confirm this file is the right month and complete; too many rows fall outside it.


## Evidence

Trace: `runs/D8__us-anthropic-claude-haiku-5-5_20261212T130127_19d675/trace.jsonl`. Causal chain: `python -m squad trace why D8__us-anthropic-claude-haiku-5-5_20261212T130127_19d675`.
