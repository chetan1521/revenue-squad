# Trace: drift_handled_rename

Scenario D3 (fare_amount renamed to fare_amt), Claude Haiku 5.5: the drift analyst proposed the mapping, deterministic gates (type, null rate, mean vs baseline) accepted it; published.

- `run.json`: outcome, budget, input hashes
- `trace.jsonl`: every span, SQL call, model call, check and decision
- `show.txt` / `why.txt`: readable timeline and causal chain
- `blobs/`: full model prompts and raw responses, full query results
- `artifacts/`: drift decision, builder SQL per attempt, candidate outputs, verdicts

Run ID: `D3__us-anthropic-claude-haiku-5-5_20261212T123223_565bee`
