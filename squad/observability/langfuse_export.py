"""Optional export of a finished run's trace to Langfuse (open source, self-hosted or cloud).

The local trace (runs/<id>/trace.jsonl + blobs) stays the source of truth. Export runs only
when the `langfuse` package is installed AND LANGFUSE_PUBLIC_KEY / LANGFUSE_SECRET_KEY are set
(LANGFUSE_HOST for self-hosted). Otherwise nothing leaves the machine.

Mapping: run -> trace; step spans -> spans; SQL calls -> spans; model calls -> generations
(model, input messages, output, token usage, cost); checks/decisions -> events.
Written for the Langfuse Python SDK v3 API; not yet exercised against a live Langfuse instance.
"""

from __future__ import annotations

import json
import os
from pathlib import Path


class ExportDisabled(Exception):
    pass


def enabled() -> bool:
    return bool(os.environ.get("LANGFUSE_PUBLIC_KEY") and os.environ.get("LANGFUSE_SECRET_KEY"))


def export_run(run_dir: Path) -> int:
    if not enabled():
        raise ExportDisabled("LANGFUSE_PUBLIC_KEY / LANGFUSE_SECRET_KEY not set")
    try:
        from langfuse import get_client  # type: ignore
    except ImportError as e:
        raise ExportDisabled("langfuse package not installed (pip install langfuse)") from e

    lf = get_client()
    events = [json.loads(l) for l in (run_dir / "trace.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    run = json.loads((run_dir / "run.json").read_text(encoding="utf-8")) if (run_dir / "run.json").exists() else {}

    def blob(ref: str | None):
        if not ref:
            return None
        p = run_dir / "blobs" / f"{ref}.json"
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None

    n = 0
    with lf.start_as_current_span(name=f"squad-run {run.get('label', run_dir.name)}",
                                  metadata={"run_id": run.get("run_id"), "status": run.get("status"),
                                            "model_id": run.get("model_id")}) as root:
        for e in events:
            t = e["type"]
            if t == "tool.llm" and e.get("status") == "ok":
                g = root.start_generation(name=e["purpose"], model=e["model_id"], input=blob(e.get("messages_ref")),
                                          output=(blob(e.get("raw_response_ref")) or {}).get("text"),
                                          usage_details={"input": e.get("tokens_in", 0), "output": e.get("tokens_out", 0)},
                                          cost_details={"total": e.get("cost_usd", 0.0)},
                                          metadata={"agent": e["agent"], "call_id": e["call_id"]})
                g.end()
            elif t == "tool.sql":
                s = root.start_span(name=f"sql {e['call_id']} [{e['agent']}]", input=e.get("sql"),
                                    output=e.get("result_preview"), metadata={"purpose": e.get("purpose")})
                s.end()
            elif t in ("check", "decision", "drift.finding", "guardrail", "error"):
                root.create_event(name=f"{t} {e.get('name') or e.get('decision_point') or e.get('id') or ''}".strip(),
                                  metadata={k: v for k, v in e.items() if k not in ("ts", "run_id")})
            else:
                continue
            n += 1
        root.update(output={"status": run.get("status"), "outputs": run.get("outputs")})
    lf.flush()
    return n
