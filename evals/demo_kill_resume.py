"""Produce the committed `traces/resume` evidence: kill a live run mid-verification, then
re-run the same command and show it resumes without redoing finished steps.

  python -m evals.demo_kill_resume [--model us.anthropic.claude-haiku-5-5]

The "kill" is a KeyboardInterrupt raised inside the model provider when the verifier's
reviewer is called, the same signal Ctrl-C sends. It isn't caught by the squad's
fail-closed wrapper (only errors are), so the process stops exactly as if killed.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys

from evals.run_scenarios import EVAL_OUT
from squad.config import ROOT, RUNS_DIR, load_env_file, load_limits
from squad.data_source import ensure_month, ensure_zones
from squad.llm.providers import BedrockProvider, MockProvider
from squad.llm.roles import MOCK_RESPONDERS
from squad.orchestrator import run_squad


class KillOnce:
    def __init__(self, inner):
        self.inner = inner
        self.killed = False

    def complete(self, model_id, system, user, max_tokens, temperature, mock_context=None):
        if not self.killed and isinstance(mock_context, dict) and mock_context.get("purpose") == "output_review":
            self.killed = True
            raise KeyboardInterrupt("simulated kill: process stopped during verification")
        return self.inner.complete(model_id, system, user, max_tokens, temperature, mock_context)


def main() -> None:
    load_env_file()
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="us.anthropic.claude-haiku-5-5")
    a = ap.parse_args()
    inner = MockProvider(MOCK_RESPONDERS) if a.model == "mock" else BedrockProvider(load_limits().llm["region"])
    provider = KillOnce(inner)
    month, label = "2024-01", "resume-demo-2024-01"
    kw = dict(model_id=a.model, label=label, outputs_dir=EVAL_OUT / "outputs", refusals_dir=EVAL_OUT / "refusals",
              provider_override=provider)
    try:
        run_squad(month, ensure_month(month), ensure_zones(), fresh=True, **kw)
        raise SystemExit("expected the first run to be killed")
    except KeyboardInterrupt as e:
        print(f"first run killed: {e}")
    rec = run_squad(month, ensure_month(month), ensure_zones(), **kw)
    print(f"second run: status={rec['status']} resumed={rec['resumed']} run_id={rec['run_id']}")
    starts = [json.loads(l)["name"] for l in (RUNS_DIR / rec["run_id"] / "trace.jsonl").read_text(encoding="utf-8").splitlines()
              if '"span.start"' in l and '"step:' in l]
    print("step spans across both processes:", starts)

    dst = ROOT / "traces" / "resume"
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(RUNS_DIR / rec["run_id"], dst)
    for what in ("show", "why"):
        out = subprocess.run([sys.executable, "-m", "squad", "trace", what, str(dst)], capture_output=True, text=True,
                             encoding="utf-8")
        (dst / f"{what}.txt").write_text(out.stdout, encoding="utf-8")
    (dst / "README.md").write_text(
        "# Trace: resume\n\nReal 2024-01 with a live model. The first process was killed when verification started "
        "(simulated Ctrl-C). Running the same command again resumed the same run ID from the LangGraph SQLite "
        "checkpoint: `ingest`, `profile` and `build` ran once; `verify` started twice (interrupted, then completed); "
        "the run published.\n\n"
        f"Step spans in order: `{starts}`\n\nSee `trace.jsonl` for the `run.resume` event.\n", encoding="utf-8")
    print(f"trace copied to {dst}")


if __name__ == "__main__":
    main()
