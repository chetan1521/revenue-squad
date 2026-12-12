# Escalation: D9__mock was NOT published

| | |
|---|---|
| **Month** | 2024-01 |
| **Label** | D9__mock |
| **Status** | **REFUSED** |
| **Run ID** | `D9__mock_20261212T123050_97ae12` |
| **Model** | `mock` |
| **Build attempts** | 0 |
| **Model calls / tokens / cost** | 1 / 324 / $0.0000 |


## Why

**Category:** `drift_stop` (step `profile`)

Drift that can't be safely handled: F2 889119 fully duplicated rows (23.07%)


## Blocking Drift Findings

| id | kind | column | detail |
|---|---|---|---|
| F2 | duplicates |  | 889119 fully duplicated rows (23.07%) |


## What a Human Must Decide

- Confirm whether the duplicated rows are real trips or a delivery error.


## Evidence

Trace: `runs/D9__mock_20261212T123050_97ae12/trace.jsonl`. Causal chain: `python -m squad trace why D9__mock_20261212T123050_97ae12`.
