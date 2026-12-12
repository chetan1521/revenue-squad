# Escalation: D11__us-anthropic-claude-haiku-5-5 was NOT published

| | |
|---|---|
| **Month** | 2024-01 |
| **Label** | D11__us-anthropic-claude-haiku-5-5 |
| **Status** | **REFUSED** |
| **Run ID** | `D11__us-anthropic-claude-haiku-5-5_20261212T130139_116ac7` |
| **Model** | `us.anthropic.claude-haiku-5-5` |
| **Build attempts** | 0 |
| **Model calls / tokens / cost** | 1 / 1207 / $0.0004 |


## Why

**Category:** `drift_stop` (step `profile`)

Drift that can't be safely handled: F1 required column 'fare_amount' missing; unrecognised columns present: ['fare_amt']


## Blocking Drift Findings

| id | kind | column | detail |
|---|---|---|---|
| F1 | schema_missing | fare_amount | proposal did not map the column: [l1] The candidate 'fare_amt' has a mean of 1817.5 against the baseline mean of 18.18 (about 100x higher), and its min and max  |


## What a Human Must Decide

- Identify which column now carries this data (or confirm it was removed). Then add the mapping to the contract or have the source fixed.


## Evidence

Trace: `runs/D11__us-anthropic-claude-haiku-5-5_20261212T130139_116ac7/trace.jsonl`. Causal chain: `python -m squad trace why D11__us-anthropic-claude-haiku-5-5_20261212T130139_116ac7`.
