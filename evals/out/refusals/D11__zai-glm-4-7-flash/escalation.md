# Escalation: D11__zai-glm-4-7-flash was NOT published

| | |
|---|---|
| **Month** | 2024-01 |
| **Label** | D11__zai-glm-4-7-flash |
| **Status** | **REFUSED** |
| **Run ID** | `D11__zai-glm-4-7-flash_20261212T123800_116ac7` |
| **Model** | `zai.glm-4.7-flash` |
| **Build attempts** | 0 |
| **Model calls / tokens / cost** | 1 / 596 / $0.0001 |


## Why

**Category:** `drift_stop` (step `profile`)

Drift that can't be safely handled: F1 required column 'fare_amount' missing; unrecognised columns present: ['fare_amt']


## Blocking Drift Findings

| id | kind | column | detail |
|---|---|---|---|
| F1 | schema_missing | fare_amount | proposal did not map the column: [l1] The candidate 'fare_amt' has a mean of 1817.5, which is 100x higher than the required mean of 18.17, indicating a unit mis |


## What a Human Must Decide

- Identify which column now carries this data (or confirm it was removed). Then add the mapping to the contract or have the source fixed.


## Evidence

Trace: `runs/D11__zai-glm-4-7-flash_20261212T123800_116ac7/trace.jsonl`. Causal chain: `python -m squad trace why D11__zai-glm-4-7-flash_20261212T123800_116ac7`.
