# Escalation: D11__us-openai-gpt-6-luna was NOT published

| | |
|---|---|
| **Month** | 2024-01 |
| **Label** | D11__us-openai-gpt-6-luna |
| **Status** | **REFUSED** |
| **Run ID** | `D11__us-openai-gpt-6-luna_20261212T124122_116ac7` |
| **Model** | `us.openai.gpt-6-luna` |
| **Build attempts** | 0 |
| **Model calls / tokens / cost** | 1 / 626 / $0.0001 |


## Why

**Category:** `drift_stop` (step `profile`)

Drift that can't be safely handled: F1 required column 'fare_amount' missing; unrecognised columns present: ['fare_amt']


## Blocking Drift Findings

| id | kind | column | detail |
|---|---|---|---|
| F1 | schema_missing | fare_amount | proposal did not map the column: [l1] The candidate has a mean far outside the missing column’s baseline, so it cannot be safely mapped. |


## What a Human Must Decide

- Identify which column now carries this data (or confirm it was removed). Then add the mapping to the contract or have the source fixed.


## Evidence

Trace: `runs/D11__us-openai-gpt-6-luna_20261212T124122_116ac7/trace.jsonl`. Causal chain: `python -m squad trace why D11__us-openai-gpt-6-luna_20261212T124122_116ac7`.
