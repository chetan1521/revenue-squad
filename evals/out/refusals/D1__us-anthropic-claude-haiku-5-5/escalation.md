# Escalation: D1__us-anthropic-claude-haiku-5-5 was NOT published

| | |
|---|---|
| **Month** | 2024-01 |
| **Label** | D1__us-anthropic-claude-haiku-5-5 |
| **Status** | **REFUSED** |
| **Run ID** | `D1__us-anthropic-claude-haiku-5-5_20261212T123836_9321f9` |
| **Model** | `us.anthropic.claude-haiku-5-5` |
| **Build attempts** | 0 |
| **Model calls / tokens / cost** | 1 / 1116 / $0.0004 |


## Why

**Category:** `drift_stop` (step `profile`)

Drift that can't be safely handled: F1 required column found with different case: 'pulocationid'


## Blocking Drift Findings

| id | kind | column | detail |
|---|---|---|---|
| F1 | schema_case | PULocationID | tightened by model proposal: [l1] The finding gives only a case difference in the name and no type, null-rate, or mean statistics, so the mapping cannot be vali |


## What a Human Must Decide

- An unexpected error occurred. Inspect the error event in the trace.


## Evidence

Trace: `runs/D1__us-anthropic-claude-haiku-5-5_20261212T123836_9321f9/trace.jsonl`. Causal chain: `python -m squad trace why D1__us-anthropic-claude-haiku-5-5_20261212T123836_9321f9`.
