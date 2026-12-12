# Trace: resume

Real 2024-01 with a live model. The first process was killed when verification started (simulated Ctrl-C). Running the same command again resumed the same run ID from the LangGraph SQLite checkpoint: `ingest`, `profile` and `build` ran once; `verify` started twice (interrupted, then completed); the run published.

Step spans in order: `['step:ingest', 'step:profile', 'step:build', 'step:verify', 'step:verify', 'step:publish']`

See `trace.jsonl` for the `run.resume` event.
