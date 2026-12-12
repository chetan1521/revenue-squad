# Escalation: D6__us-anthropic-claude-haiku-5-5 was NOT published

| | |
|---|---|
| **Month** | 2024-01 |
| **Label** | D6__us-anthropic-claude-haiku-5-5 |
| **Status** | **REFUSED** |
| **Run ID** | `D6__us-anthropic-claude-haiku-5-5_20261212T130108_9337e3` |
| **Model** | `us.anthropic.claude-haiku-5-5` |
| **Build attempts** | 0 |
| **Model calls / tokens / cost** | 1 / 654 / $0.0002 |


## Why

**Category:** `drift_stop` (step `profile`)

Drift that can't be safely handled: F2 fare_amount mean 1817.51 is 100.00x the baseline (18.18); possible unit or meaning change


## Blocking Drift Findings

| id | kind | column | detail |
|---|---|---|---|
| F2 | stats | fare_amount | fare_amount mean 1817.51 is 100.00x the baseline (18.18); possible unit or meaning change |


## What a Human Must Decide

- Confirm the units and meaning of this column with the data owner (for example, dollars vs cents).


## Evidence

Trace: `runs/D6__us-anthropic-claude-haiku-5-5_20261212T130108_9337e3/trace.jsonl`. Causal chain: `python -m squad trace why D6__us-anthropic-claude-haiku-5-5_20261212T130108_9337e3`.
