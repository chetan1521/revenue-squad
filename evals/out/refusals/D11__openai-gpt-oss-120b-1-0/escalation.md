# Escalation: D11__openai-gpt-oss-120b-1-0 was NOT published

| | |
|---|---|
| **Month** | 2024-01 |
| **Label** | D11__openai-gpt-oss-120b-1-0 |
| **Status** | **REFUSED** |
| **Run ID** | `D11__openai-gpt-oss-120b-1-0_20261212T124347_116ac7` |
| **Model** | `openai.gpt-oss-120b-1:0` |
| **Build attempts** | 0 |
| **Model calls / tokens / cost** | 1 / 856 / $0.0003 |


## Why

**Category:** `drift_stop` (step `profile`)

Drift that can't be safely handled: F1 required column 'fare_amount' missing; unrecognised columns present: ['fare_amt']


## Blocking Drift Findings

| id | kind | column | detail |
|---|---|---|---|
| F1 | schema_missing | fare_amount | proposal did not map the column: [l1] Candidate 'fare_amt' does not match required mean, so the required column cannot be safely substituted |


## What a Human Must Decide

- Identify which column now carries this data (or confirm it was removed). Then add the mapping to the contract or have the source fixed.


## Evidence

Trace: `runs/D11__openai-gpt-oss-120b-1-0_20261212T124347_116ac7/trace.jsonl`. Causal chain: `python -m squad trace why D11__openai-gpt-oss-120b-1-0_20261212T124347_116ac7`.
