# Escalation: D5__us-openai-gpt-6-luna was NOT published

| | |
|---|---|
| **Month** | 2024-01 |
| **Label** | D5__us-openai-gpt-6-luna |
| **Status** | **REFUSED** |
| **Run ID** | `D5__us-openai-gpt-6-luna_20261212T124100_ddef6f` |
| **Model** | `us.openai.gpt-6-luna` |
| **Build attempts** | 0 |
| **Model calls / tokens / cost** | 1 / 378 / $0.0001 |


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

Trace: `runs/D5__us-openai-gpt-6-luna_20261212T124100_ddef6f/trace.jsonl`. Causal chain: `python -m squad trace why D5__us-openai-gpt-6-luna_20261212T124100_ddef6f`.
