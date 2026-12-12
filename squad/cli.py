"""Command line.

  python -m squad run --month 2025-01                 # the one command
  python -m squad run --month 2024-01 --model mock    # offline, no credentials
  python -m squad run --month 2024-01 --source data/scenarios/x.parquet --label 2024-01__D5
  python -m squad run --month 2025-06 -v               # verbose: full SQL, full model prompts and replies
  python -m squad trace log <run_id> [-v]             # replay a past run's step-by-step log
  python -m squad trace show|why|sql <run_id>  |  trace llm <run_id> [<call_id>]
  python -m squad baseline --months 2024-01
  python -m squad spend
"""

from __future__ import annotations

import argparse
import sys
import tempfile
from pathlib import Path

from squad.config import RUNS_DIR, SPEND_DIR, load_env_file, load_limits


def _cmd_run(a: argparse.Namespace) -> int:
    from squad.data_source import ensure_month, ensure_zones, validate_month
    from squad.errors import SquadError
    from squad.orchestrator import run_squad

    month = validate_month(a.month)
    try:
        source = Path(a.source) if a.source else ensure_month(month)
        zones = ensure_zones()
    except SquadError as e:
        print(f"REFUSED before start: {e}", file=sys.stderr)
        return 2
    from squad.observability.console import attach

    level = 0 if a.quiet else (2 if a.verbose else 1)
    label = a.label or (f"{month}-mock" if a.model == "mock" else None)  # offline runs never overwrite real outputs
    rec = run_squad(month, source, zones, model_id=a.model, label=label, fresh=a.fresh, resume_run_id=a.resume,
                    on_runtime=attach(level))
    print(f"\n{rec['status']}  run={rec['run_id']}  model={rec['model_id']}  attempts={rec['attempts']}  "
          f"{rec['duration_s']}s  llm_calls={rec['budget']['llm_calls'][0]}  cost=${rec['budget']['cost_usd'][0]:.4f}"
          + ("  (resumed)" if rec["resumed"] else ""))
    if rec["status"] == "PASS":
        print(f"output:  {rec['outputs']['output_dir']}")
    else:
        r = rec.get("refusal") or {}
        print(f"refusal: {r.get('category')}: {str(r.get('reason'))[:300]}")
        if rec.get("outputs"):
            print(f"escalation: {rec['outputs'].get('refusal_dir')}/escalation.md")
    print(f"log:     runs/{rec['run_id']}/run.log   (full detail: every SQL, prompt and reply)")
    print(f"trace:   runs/{rec['run_id']}/trace.jsonl   (python -m squad trace why {rec['run_id']})")
    return 0 if rec["status"] == "PASS" else 1


def _cmd_trace(a: argparse.Namespace) -> int:
    from squad.observability import viewer

    run_dir = Path(a.run_id) if Path(a.run_id).exists() else RUNS_DIR / a.run_id
    if a.what == "show":
        print(viewer.show(run_dir))
    elif a.what == "why":
        print(viewer.why(run_dir))
    elif a.what == "sql":
        print(viewer.sql(run_dir, a.agent))
    elif a.what == "llm":
        print(viewer.llm(run_dir, a.call_id))
    elif a.what == "log":
        from squad.observability.console import render_run
        print(render_run(run_dir, 2 if a.verbose else 1))
    return 0


def _cmd_baseline(a: argparse.Namespace) -> int:
    from squad.data_source import ensure_month, ensure_zones
    from squad.drift.baseline import build_baseline, save_baseline

    months = a.months.split(",")
    with tempfile.TemporaryDirectory() as d:
        b = build_baseline({m: ensure_month(m) for m in months}, ensure_zones(), Path(d))
    save_baseline(b)
    print(f"baseline written from {months}: {b.row_count_mean:.0f} rows (mean), payment types {b.payment_types_seen}")
    return 0


def _cmd_spend(_a: argparse.Namespace) -> int:
    from squad.harness.ledger import SpendLedger

    lim = load_limits()
    s = SpendLedger(SPEND_DIR / "ledger.jsonl", lim.spend["hard_cap_usd"], lim.spend["working_cap_usd"]).summary()
    print(f"total ${s['total_usd']:.4f} of working cap ${s['working_cap_usd']:.2f} (hard cap ${s['hard_cap_usd']:.2f})")
    for m, v in sorted(s["by_model"].items(), key=lambda kv: -kv[1]["cost_usd"]):
        print(f"  {m:45s} {v['calls']:4d} calls  {v['tokens_in']:8d} in  {v['tokens_out']:7d} out  ${v['cost_usd']:.4f}")
    return 0


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):  # Windows consoles default to cp1252
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    load_env_file()
    p = argparse.ArgumentParser(prog="squad", description="Revenue agent squad")
    sub = p.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("run", help="produce the revenue summary for a month")
    r.add_argument("--month", required=True, help="YYYY-MM")
    r.add_argument("--model", default=None, help="Bedrock model id, or 'mock' for offline (default from config/limits.yaml)")
    r.add_argument("--source", default=None, help="use this parquet instead of downloading (e.g. a drift scenario)")
    r.add_argument("--label", default=None, help="output folder name (default: the month)")
    r.add_argument("--fresh", action="store_true", help="start a new run instead of resuming an unfinished one")
    r.add_argument("--resume", default=None, help="resume this run id")
    r.add_argument("-v", "--verbose", action="store_true",
                   help="also print full SQL, full model prompts and replies (always written to runs/<id>/run.log)")
    r.add_argument("-q", "--quiet", action="store_true", help="print only the final result")
    r.set_defaults(fn=_cmd_run)

    t = sub.add_parser("trace", help="inspect a run")
    t.add_argument("what", choices=["log", "show", "why", "sql", "llm"])
    t.add_argument("run_id")
    t.add_argument("call_id", nargs="?")
    t.add_argument("--agent", default=None)
    t.add_argument("-v", "--verbose", action="store_true", help="with `log`: full SQL, prompts and replies")
    t.set_defaults(fn=_cmd_trace)

    b = sub.add_parser("baseline", help="rebuild the baseline (human-only action)")
    b.add_argument("--months", required=True)
    b.set_defaults(fn=_cmd_baseline)

    s = sub.add_parser("spend", help="LLM spend so far")
    s.set_defaults(fn=_cmd_spend)

    a = p.parse_args(argv)
    return a.fn(a)
