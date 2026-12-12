# Escalation: D11__amazon-nova-micro-v1-0 was NOT published

| | |
|---|---|
| **Month** | 2024-01 |
| **Label** | D11__amazon-nova-micro-v1-0 |
| **Status** | **REFUSED** |
| **Run ID** | `D11__amazon-nova-micro-v1-0_20261212T123527_116ac7` |
| **Model** | `amazon.nova-micro-v1:0` |
| **Build attempts** | 0 |
| **Model calls / tokens / cost** | 1 / 629 / $0.0000 |


## Why

**Category:** `drift_stop` (step `profile`)

Drift that can't be safely handled: F1 required column 'fare_amount' missing; unrecognised columns present: ['fare_amt']


## Blocking Drift Findings

| id | kind | column | detail |
|---|---|---|---|
| F1 | schema_missing | fare_amount | proposed mapping 'fare_amt' rejected; failed gates: ['mean_matches_baseline'] |


## What a Human Must Decide

- Identify which column now carries this data (or confirm it was removed). Then add the mapping to the contract or have the source fixed.


## Evidence

Trace: `runs/D11__amazon-nova-micro-v1-0_20261212T123527_116ac7/trace.jsonl`. Causal chain: `python -m squad trace why D11__amazon-nova-micro-v1-0_20261212T123527_116ac7`.
