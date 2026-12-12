# Escalation: D5__zai-glm-4-7-flash was NOT published

| | |
|---|---|
| **Month** | 2024-01 |
| **Label** | D5__zai-glm-4-7-flash |
| **Status** | **REFUSED** |
| **Run ID** | `D5__zai-glm-4-7-flash_20261212T123738_ddef6f` |
| **Model** | `zai.glm-4.7-flash` |
| **Build attempts** | 0 |
| **Model calls / tokens / cost** | 1 / 380 / $0.0000 |


## Why

**Category:** `drift_stop` (step `profile`)

Drift that can't be safely handled: F1 payment_type values not in the contract: {'9': 59214} (rows). Money that can't be classified is not reported.


## Blocking Drift Findings

| id | kind | column | detail |
|---|---|---|---|
| F1 | domain | payment_type | payment_type values not in the contract: {'9': 59214} (rows). Money that can't be classified is not reported. |


## What a Human Must Decide

- Classify the unknown code(s). If valid, add them to `domains` in config/contract.yaml with a label; if not, have the data owner correct the file.


## Evidence

Trace: `runs/D5__zai-glm-4-7-flash_20261212T123738_ddef6f/trace.jsonl`. Causal chain: `python -m squad trace why D5__zai-glm-4-7-flash_20261212T123738_ddef6f`.
