# Escalation: D9__us-anthropic-claude-haiku-5-5 was NOT published

| | |
|---|---|
| **Month** | 2024-01 |
| **Label** | D9__us-anthropic-claude-haiku-5-5 |
| **Status** | **REFUSED** |
| **Run ID** | `D9__us-anthropic-claude-haiku-5-5_20261212T130131_97ae12` |
| **Model** | `us.anthropic.claude-haiku-5-5` |
| **Build attempts** | 0 |
| **Model calls / tokens / cost** | 1 / 605 / $0.0001 |


## Why

**Category:** `drift_stop` (step `profile`)

Drift that can't be safely handled: F2 889119 fully duplicated rows (23.07%)


## Blocking Drift Findings

| id | kind | column | detail |
|---|---|---|---|
| F2 | duplicates |  | 889119 fully duplicated rows (23.07%) |


## What a Human Must Decide

- Confirm whether the duplicated rows are real trips or a delivery error.


## Evidence

Trace: `runs/D9__us-anthropic-claude-haiku-5-5_20261212T130131_97ae12/trace.jsonl`. Causal chain: `python -m squad trace why D9__us-anthropic-claude-haiku-5-5_20261212T130131_97ae12`.
