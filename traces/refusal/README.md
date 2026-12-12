# Trace: refusal

Scenario D5 (unknown payment_type 9 on ~2% of rows), Claude Haiku 5.5: refused with an escalation; nothing published.

- `run.json`: outcome, budget, input hashes
- `trace.jsonl`: every span, SQL call, model call, check and decision
- `show.txt` / `why.txt`: readable timeline and causal chain
- `blobs/`: full model prompts and raw responses, full query results
- `artifacts/`: drift decision, builder SQL per attempt, candidate outputs, verdicts

Run ID: `D5__us-anthropic-claude-haiku-5-5_20261212T123243_ddef6f`
