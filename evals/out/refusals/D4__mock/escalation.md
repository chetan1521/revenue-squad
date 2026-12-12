# Escalation: D4__mock was NOT published

| | |
|---|---|
| **Month** | 2024-01 |
| **Label** | D4__mock |
| **Status** | **REFUSED** |
| **Run ID** | `D4__mock_20261212T123045_55fe82` |
| **Model** | `mock` |
| **Build attempts** | 0 |
| **Model calls / tokens / cost** | 1 / 334 / $0.0000 |


## Why

**Category:** `drift_stop` (step `profile`)

Drift that can't be safely handled: F1 required column 'tip_amount' missing and no candidate column exists


## Blocking Drift Findings

| id | kind | column | detail |
|---|---|---|---|
| F1 | schema_missing | tip_amount | required column 'tip_amount' missing and no candidate column exists |


## What a Human Must Decide

- Identify which column now carries this data (or confirm it was removed). Then add the mapping to the contract or have the source fixed.


## Evidence

Trace: `runs/D4__mock_20261212T123045_55fe82/trace.jsonl`. Causal chain: `python -m squad trace why D4__mock_20261212T123045_55fe82`.
