# Trace: repair_loop

Real 2024-01, Claude Haiku 5.5, before fix I-6: attempt 1 rejected (by a harness bug, see notes), feedback sent, attempt 2 accepted. Shows the repair loop working live.

- `run.json`: outcome, budget, input hashes
- `trace.jsonl`: every span, SQL call, model call, check and decision
- `show.txt` / `why.txt`: readable timeline and causal chain
- `blobs/`: full model prompts and raw responses, full query results
- `artifacts/`: drift decision, builder SQL per attempt, candidate outputs, verdicts

Run ID: `2024-01_20261212T122729_c4d59d`
