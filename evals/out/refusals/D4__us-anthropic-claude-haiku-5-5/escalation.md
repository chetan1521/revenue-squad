# Escalation: D4__us-anthropic-claude-haiku-5-5 was NOT published

| | |
|---|---|
| **Month** | 2024-01 |
| **Label** | D4__us-anthropic-claude-haiku-5-5 |
| **Status** | **REFUSED** |
| **Run ID** | `D4__us-anthropic-claude-haiku-5-5_20261212T130101_55fe82` |
| **Model** | `us.anthropic.claude-haiku-5-5` |
| **Build attempts** | 0 |
| **Model calls / tokens / cost** | 1 / 608 / $0.0001 |


## Why

**Category:** `drift_stop` (step `profile`)

Drift that can't be safely handled: F1 required column 'tip_amount' missing and no candidate column exists


## Blocking Drift Findings

| id | kind | column | detail |
|---|---|---|---|
| F1 | schema_missing | tip_amount | required column 'tip_amount' missing and no candidate column exists |


## What a Human Must Decide

- Identify which column now carries this data (or confirm it was removed). Then add the mapping to the contract or have the source fixed.


## Evidence

Trace: `runs/D4__us-anthropic-claude-haiku-5-5_20261212T130101_55fe82/trace.jsonl`. Causal chain: `python -m squad trace why D4__us-anthropic-claude-haiku-5-5_20261212T130101_55fe82`.
