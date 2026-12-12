# Escalation: D11__mistral-mistral-large-3-675b-instruct was NOT published

| | |
|---|---|
| **Month** | 2024-01 |
| **Label** | D11__mistral-mistral-large-3-675b-instruct |
| **Status** | **REFUSED** |
| **Run ID** | `D11__mistral-mistral-large-3-675b-instruct_20261212T124759_116ac7` |
| **Model** | `mistral.mistral-large-3-675b-instruct` |
| **Build attempts** | 0 |
| **Model calls / tokens / cost** | 1 / 616 / $0.0004 |


## Why

**Category:** `drift_stop` (step `profile`)

Drift that can't be safely handled: F1 required column 'fare_amount' missing; unrecognised columns present: ['fare_amt']


## Blocking Drift Findings

| id | kind | column | detail |
|---|---|---|---|
| F1 | schema_missing | fare_amount | proposal did not map the column: [l1] Candidate column 'fare_amt' mean does not match the missing column's baseline mean. |


## What a Human Must Decide

- Identify which column now carries this data (or confirm it was removed). Then add the mapping to the contract or have the source fixed.


## Evidence

Trace: `runs/D11__mistral-mistral-large-3-675b-instruct_20261212T124759_116ac7/trace.jsonl`. Causal chain: `python -m squad trace why D11__mistral-mistral-large-3-675b-instruct_20261212T124759_116ac7`.
