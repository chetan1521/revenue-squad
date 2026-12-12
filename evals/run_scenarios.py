"""Run the squad end to end on drift scenarios and real months; produce a scorecard.

  python -m evals.run_scenarios --model mock
  python -m evals.run_scenarios --model us.anthropic.claude-haiku-5-5 --only D0,D3,D5
"""

from __future__ import annotations

import argparse
import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from evals.drift_generator import generate
from evals.scenarios import SCENARIOS
from squad.config import DATA_DIR, ROOT, RUNS_DIR, load_env_file
from squad.data_source import ensure_month, ensure_zones
from squad.orchestrator import run_squad

EVAL_OUT = ROOT / "evals" / "out"
RESULTS_DIR = ROOT / "evals" / "results"

# Real months are cases too: the brief's reference months, with their known outcome.
REAL_CASES = {"R2024": ("2024-01", "PASS"), "R2025": ("2025-01", "PASS")}


@dataclass
class CaseResult:
    case: str
    title: str
    expected: str
    status: str
    correct: bool
    refusal_category: str | None
    attempts: int
    llm_calls: int
    tokens_in: int
    tokens_out: int
    cost_usd: float
    duration_s: float
    reasks: int
    model_overrides: int
    run_id: str


def slug(model: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", model.lower()).strip("-")[:40]


def _trace_stats(run_id: str) -> dict[str, int]:
    p = RUNS_DIR / run_id / "trace.jsonl"
    ev = [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]
    llm = [e for e in ev if e["type"] == "tool.llm" and e.get("status") == "ok"]
    return {
        "tokens_in": sum(e.get("tokens_in", 0) for e in llm),
        "tokens_out": sum(e.get("tokens_out", 0) for e in llm),
        "reasks": sum(1 for e in llm if e.get("reask_of")),
        "model_overrides": sum(1 for e in ev if e["type"] == "decision" and e.get("overridden")),
    }


def run_case(case: str, model: str, base: Path, zones: Path) -> CaseResult:
    if case in REAL_CASES:
        month, expected = REAL_CASES[case]
        source, title = ensure_month(month), f"Real month {month}"
    else:
        s = SCENARIOS[case]
        month, expected, title = "2024-01", s.expected_status, s.title
        source = generate(base, case)
    label = f"{case}__{slug(model)}"
    rec = run_squad(month, source, zones, model_id=model, label=label, fresh=True,
                    outputs_dir=EVAL_OUT / "outputs", refusals_dir=EVAL_OUT / "refusals")
    t = _trace_stats(rec["run_id"])
    b = rec["budget"]
    return CaseResult(case=case, title=title, expected=expected, status=rec["status"],
                      correct=rec["status"] == expected, refusal_category=(rec.get("refusal") or {}).get("category"),
                      attempts=rec.get("attempts") or 0, llm_calls=b["llm_calls"][0], tokens_in=t["tokens_in"],
                      tokens_out=t["tokens_out"], cost_usd=round(b["cost_usd"][0], 6), duration_s=rec["duration_s"],
                      reasks=t["reasks"], model_overrides=t["model_overrides"], run_id=rec["run_id"])


def run_cases(model: str, cases: list[str]) -> list[CaseResult]:
    base, zones = DATA_DIR / "yellow_tripdata_2024-01.parquet", ensure_zones()
    out = []
    for c in cases:
        r = run_case(c, model, base, zones)
        print(f"  {'OK ' if r.correct else 'BAD'} {c:5s} expected={r.expected:7s} got={r.status:7s} "
              f"attempts={r.attempts} calls={r.llm_calls} ${r.cost_usd:.4f} {r.duration_s}s"
              + (f" [{r.refusal_category}]" if r.refusal_category else ""))
        out.append(r)
    return out


def save(model: str, results: list[CaseResult]) -> Path:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    p = RESULTS_DIR / f"{slug(model)}.json"
    p.write_text(json.dumps({"model": model, "results": [asdict(r) for r in results]}, indent=2), encoding="utf-8")
    return p


def scorecard_md(model: str, results: list[CaseResult]) -> str:
    rows = "\n".join(
        f"| {r.case} | {r.title} | {r.expected} | {r.status} | {'✅' if r.correct else '❌'} | {r.refusal_category or '-'} | "
        f"{r.attempts} | {r.llm_calls} | ${r.cost_usd:.4f} | `{r.run_id}` |" for r in results)
    ok = sum(r.correct for r in results)
    return (f"### Scorecard: `{model}`: {ok}/{len(results)} correct\n\n"
            "| Case | Scenario | Expected | Got | | Refusal category | Attempts | Model calls | Cost | Run |\n"
            "|---|---|---|---|---|---|---|---|---|---|\n" + rows + "\n")


def main() -> None:
    load_env_file()
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="mock")
    ap.add_argument("--only", default="")
    a = ap.parse_args()
    cases = a.only.split(",") if a.only else list(REAL_CASES) + list(SCENARIOS)
    res = run_cases(a.model, cases)
    print(f"saved {save(a.model, res)}")
    print(scorecard_md(a.model, res))


if __name__ == "__main__":
    main()
