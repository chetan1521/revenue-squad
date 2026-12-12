# Escalation: D11__us-anthropic-claude-sonnet-5-5 was NOT published

| | |
|---|---|
| **Month** | 2024-01 |
| **Label** | D11__us-anthropic-claude-sonnet-5-5 |
| **Status** | **REFUSED** |
| **Run ID** | `D11__us-anthropic-claude-sonnet-5-5_20261212T124938_116ac7` |
| **Model** | `us.anthropic.claude-sonnet-5-5` |
| **Build attempts** | 0 |
| **Model calls / tokens / cost** | 1 / 1099 / $0.0061 |


## Why

**Category:** `drift_stop` (step `profile`)

Drift that can't be safely handled: F1 required column 'fare_amount' missing; unrecognised columns present: ['fare_amt']


## Blocking Drift Findings

| id | kind | column | detail |
|---|---|---|---|
| F1 | schema_missing | fare_amount | proposal did not map the column: [l1] Candidate fare_amt has mean 1817.5 versus baseline 18.18 (about 100x, likely a unit change or corruption) with extreme min |


## What a Human Must Decide

- Identify which column now carries this data (or confirm it was removed). Then add the mapping to the contract or have the source fixed.


## Evidence

Trace: `runs/D11__us-anthropic-claude-sonnet-5-5_20261212T124938_116ac7/trace.jsonl`. Causal chain: `python -m squad trace why D11__us-anthropic-claude-sonnet-5-5_20261212T124938_116ac7`.
