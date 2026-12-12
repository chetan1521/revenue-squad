# Escalation: D10__mock was NOT published

| | |
|---|---|
| **Month** | 2024-01 |
| **Label** | D10__mock |
| **Status** | **REFUSED** |
| **Run ID** | `D10__mock_20261212T123051_2a8ba2` |
| **Model** | `mock` |
| **Build attempts** | 0 |
| **Model calls / tokens / cost** | 1 / 326 / $0.0000 |


## Why

**Category:** `drift_stop` (step `profile`)

Drift that can't be safely handled: F2 tip_amount null rate 100.00% exceeds 1.00%


## Blocking Drift Findings

| id | kind | column | detail |
|---|---|---|---|
| F2 | stats | tip_amount | tip_amount null rate 100.00% exceeds 1.00% |


## What a Human Must Decide

- Confirm the units and meaning of this column with the data owner (for example, dollars vs cents).


## Evidence

Trace: `runs/D10__mock_20261212T123051_2a8ba2/trace.jsonl`. Causal chain: `python -m squad trace why D10__mock_20261212T123051_2a8ba2`.
