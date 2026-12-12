# Escalation: D8__mock was NOT published

| | |
|---|---|
| **Month** | 2024-01 |
| **Label** | D8__mock |
| **Status** | **REFUSED** |
| **Run ID** | `D8__mock_20261212T123049_19d675` |
| **Model** | `mock` |
| **Build attempts** | 0 |
| **Model calls / tokens / cost** | 1 / 335 / $0.0000 |


## Why

**Category:** `drift_stop` (step `profile`)

Drift that can't be safely handled: F1 296405 rows (10.00%) outside the target month exceed the threshold


## Blocking Drift Findings

| id | kind | column | detail |
|---|---|---|---|
| F1 | temporal | tpep_pickup_datetime | 296405 rows (10.00%) outside the target month exceed the threshold |


## What a Human Must Decide

- Confirm this file is the right month and complete; too many rows fall outside it.


## Evidence

Trace: `runs/D8__mock_20261212T123049_19d675/trace.jsonl`. Causal chain: `python -m squad trace why D8__mock_20261212T123049_19d675`.
