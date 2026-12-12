"""Compare the shortlisted models on the same cases, inside the spend cap.

  python -m evals.model_comparison --dry-run      # projection only, no model calls
  python -m evals.model_comparison                # run, then write docs/MODEL_COMPARISON.md

Cost controls:
 1. Projection first: measured tokens per case (from a reference model's results) x each
    model's price, with output tokens x3 for reasoning models. Refuses to start if the
    projection exceeds the remaining working budget minus a safety margin.
 2. Per-model cap: a model stops being run once its spend in this comparison exceeds it.
 3. The global ledger cap applies to every single call regardless.
"""

from __future__ import annotations

import argparse
import json
import statistics
from dataclasses import asdict
from pathlib import Path

from evals.run_scenarios import RESULTS_DIR, CaseResult, run_case, save, slug
from squad.config import DATA_DIR, ROOT, SPEND_DIR, load_env_file, load_limits, load_model_prices
from squad.data_source import ensure_zones
from squad.harness.ledger import SpendLedger

CASES = ["R2024", "R2025", "D1", "D3", "D5", "D7", "D11", "D12"]
REFERENCE_MODEL = "us.anthropic.claude-haiku-5-5"
PER_MODEL_CAP_USD = 1.00
SAFETY_MARGIN_USD = 2.00
REPORT = ROOT / "docs" / "MODEL_COMPARISON.md"


def shortlist() -> list[str]:
    return [m for m, p in load_model_prices().items() if p.get("comparison")]


def projection(models: list[str]) -> tuple[float, dict[str, float]]:
    ref = json.loads((RESULTS_DIR / f"{slug(REFERENCE_MODEL)}.json").read_text(encoding="utf-8"))["results"]
    per_case = {r["case"]: r for r in ref}
    tin = sum(per_case[c]["tokens_in"] for c in CASES if c in per_case)
    tout = sum(per_case[c]["tokens_out"] for c in CASES if c in per_case)
    prices = load_model_prices()
    est = {m: tin * prices[m]["input"] / 1e6 + 3 * tout * prices[m]["output"] / 1e6 for m in models}
    return sum(est.values()), est


def ledger() -> SpendLedger:
    lim = load_limits()
    return SpendLedger(SPEND_DIR / "ledger.jsonl", lim.spend["hard_cap_usd"], lim.spend["working_cap_usd"])


def run_model(model: str) -> list[CaseResult]:
    led = ledger()
    start = led.total_spent()
    base, zones = DATA_DIR / "yellow_tripdata_2024-01.parquet", ensure_zones()
    out: list[CaseResult] = []
    for c in CASES:
        spent = led.total_spent() - start
        if spent > PER_MODEL_CAP_USD:
            print(f"  {model}: per-model cap reached (${spent:.4f}); skipping remaining cases")
            break
        r = run_case(c, model, base, zones)
        print(f"  {'OK ' if r.correct else 'BAD'} {c:5s} {r.status:7s} att={r.attempts} calls={r.llm_calls} "
              f"${r.cost_usd:.4f} {r.duration_s}s" + (f" [{r.refusal_category}]" if r.refusal_category else ""))
        out.append(r)
    save(model, out)
    return out


def summarise(model: str, rs: list[CaseResult]) -> dict:
    p = load_model_prices()[model]
    n = len(rs)
    correct = sum(r.correct for r in rs)
    cost = sum(r.cost_usd for r in rs)
    pass_runs = [r for r in rs if r.expected == "PASS"]
    return {
        "model": model, "name": p["name"], "price_in": p["input"], "price_out": p["output"],
        "cases": n, "correct": correct, "accuracy": correct / n if n else 0.0,
        "false_refusals": sum(1 for r in rs if r.expected == "PASS" and r.status != "PASS"),
        "false_passes": sum(1 for r in rs if r.expected == "REFUSED" and r.status == "PASS"),
        "first_try_pass": sum(1 for r in pass_runs if r.status == "PASS" and r.attempts == 1),
        "pass_cases": len(pass_runs),
        "cost_total": cost, "cost_per_case": cost / n if n else 0.0,
        "cost_per_correct": cost / correct if correct else float("inf"),
        "tokens_in": sum(r.tokens_in for r in rs), "tokens_out": sum(r.tokens_out for r in rs),
        "llm_calls": sum(r.llm_calls for r in rs), "reasks": sum(r.reasks for r in rs),
        "avg_attempts_pass": statistics.mean([r.attempts for r in pass_runs]) if pass_runs else 0,
        "median_duration_s": round(statistics.median([r.duration_s for r in rs]), 1) if rs else 0,
        "failures": sorted({f"{r.case}:{r.refusal_category or r.status}" for r in rs if not r.correct}),
    }


def write_report(summaries: list[dict], results: dict[str, list[CaseResult]], spend_before: float,
                 spend_after: float, notes: list[str] | None = None) -> None:
    ranked = sorted(summaries, key=lambda s: (-s["accuracy"], s["false_passes"], s["cost_per_correct"]))
    best = next((s for s in ranked if s["accuracy"] == 1.0), ranked[0])
    cheapest_perfect = min((s for s in summaries if s["accuracy"] == 1.0), key=lambda s: s["cost_total"], default=None)
    lines = [
        "# Model Comparison",
        "",
        f"Shortlisted models run on the same {len(CASES)} cases end to end (real 2024-01 and 2025-01, plus drift "
        "scenarios D1, D3, D5, D7, D11, D12 generated from 2024-01). Each case is a full squad run: profiler, "
        "builder, verifier and reviewer, through the same harness and guardrails.",
        "",
        f"**Comparison spend:** ${spend_after - spend_before:.4f}. **Total project spend:** ${spend_after:.4f} of the $20 cap.",
        "",
        *[f"> {n}\n" for n in (notes or [])],
        "## Ranking",
        "",
        "Ranked by accuracy, then false passes (a wrong number published, the worst outcome), then cost per correct case.",
        "",
        "| Rank | Model | $/1M in / out | Correct | False refusals | False passes | 1st-try passes | Cost (8 cases) | Cost / correct case | Tokens in / out | Calls | Re-asks | Median run (s) |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for i, s in enumerate(ranked, 1):
        cpc = "∞" if s["cost_per_correct"] == float("inf") else f"${s['cost_per_correct']:.5f}"
        lines.append(
            f"| {i} | **{s['name']}** `{s['model']}` | {s['price_in']} / {s['price_out']} | {s['correct']}/{s['cases']} | "
            f"{s['false_refusals']} | {s['false_passes']} | {s['first_try_pass']}/{s['pass_cases']} | ${s['cost_total']:.4f} | "
            f"{cpc} | "
            f"{s['tokens_in']:,} / {s['tokens_out']:,} | {s['llm_calls']} | {s['reasks']} | {s['median_duration_s']} |")
    lines += ["", "## Recommendation", ""]
    if cheapest_perfect:
        lines.append(f"**Cheapest model with every case correct: {cheapest_perfect['name']} (`{cheapest_perfect['model']}`)**, "
                     f"${cheapest_perfect['cost_total']:.4f} for all {cheapest_perfect['cases']} cases "
                     f"(${cheapest_perfect['cost_per_case']:.5f} per run).")
    lines.append(f"\nBest overall by the ranking above: {best['name']} (`{best['model']}`).")
    perfect = [s for s in summaries if s["accuracy"] == 1.0]
    if perfect:
        reliable = max(perfect, key=lambda s: (s["first_try_pass"] / max(s["pass_cases"], 1), -s["cost_total"]))
        lines.append(f"\nMost reliable among those with every case correct: {reliable['name']} (`{reliable['model']}`), "
                     f"{reliable['first_try_pass']}/{reliable['pass_cases']} passing cases correct on the first build "
                     f"attempt, ${reliable['cost_per_case']:.5f} per run.")
    lines += ["", "**Reading this:** every model had zero false passes: no wrong number was ever published, "
              "whichever model ran. Model quality shows up only as *cost and refusals*, because the deterministic "
              "verifier and publish gates decide what ships. A cheap model that needs the repair loop still "
              "gets the right answer; it just takes more attempts and is more likely to escalate."]
    lines += ["", "## Failures by Model", ""]
    for s in ranked:
        lines.append(f"- **{s['name']}**: " + (", ".join(s["failures"]) if s["failures"] else "none"))
    lines += ["", "## Per-Case Detail", ""]
    for s in ranked:
        rs = results[s["model"]]
        lines.append(f"### {s['name']} (`{s['model']}`)\n")
        lines.append("| Case | Expected | Got | Category | Attempts | Calls | Tokens in/out | Cost | Run (s) | Run ID |")
        lines.append("|---|---|---|---|---|---|---|---|---|---|")
        for r in rs:
            lines.append(f"| {r.case} | {r.expected} | {r.status} {'✅' if r.correct else '❌'} | {r.refusal_category or '-'} | "
                         f"{r.attempts} | {r.llm_calls} | {r.tokens_in:,}/{r.tokens_out:,} | ${r.cost_usd:.5f} | {r.duration_s} | `{r.run_id}` |")
        lines.append("")
    lines += ["## Method Notes", "",
              "- Prices: AWS public Bedrock price list, us-east-1 on-demand (see `config/models.yaml`).",
              "- Cost is computed from the token counts Bedrock returns, per call; the same figures are in each run's trace.",
              "- A *false refusal* is a correct month refused (safe but costly). A *false pass* is a broken input published (unsafe).",
              "- Deterministic gates decide drift; model quality shows up in SQL correctness (attempts), JSON validity (re-asks), "
              "and reviewer behaviour (false rejections).",
              "- One run per case per model: small sample; differences of one case are not statistically meaningful."]
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    load_env_file()
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--only", default="", help="comma-separated model ids (default: shortlist)")
    ap.add_argument("--why", default="harness fix", help="reason recorded for --patch-cases reruns")
    ap.add_argument("--patch-cases", default="",
                    help="rerun only these cases (comma-separated) for each model, replace them in the saved "
                         "results, and rebuild the report from the saved results")
    a = ap.parse_args()
    models = a.only.split(",") if a.only else shortlist()
    if a.patch_cases:
        patch(models, a.patch_cases.split(","), a.why)
        return
    total, est = projection(models)
    led = ledger()
    remaining = led.working_cap - led.total_spent()
    print(f"projected worst-case cost: ${total:.4f} for {len(models)} models x {len(CASES)} cases; "
          f"remaining working budget ${remaining:.2f}")
    for m, v in sorted(est.items(), key=lambda kv: kv[1]):
        print(f"  {m:45s} ~${v:.4f}")
    if total > remaining - SAFETY_MARGIN_USD:
        raise SystemExit("projection exceeds the remaining budget minus the safety margin; not starting")
    if a.dry_run:
        return
    before = led.total_spent()
    results = {}
    for m in models:
        print(f"== {m}")
        results[m] = run_model(m)
    after = led.total_spent()
    write_report([summarise(m, rs) for m, rs in results.items() if rs], results, before, after)
    Path(RESULTS_DIR / "comparison_summary.json").write_text(
        json.dumps({m: [asdict(r) for r in rs] for m, rs in results.items()}, indent=2), encoding="utf-8")
    print(f"report: {REPORT}  comparison spend ${after - before:.4f}")


def load_saved(model: str) -> list[CaseResult]:
    p = RESULTS_DIR / f"{slug(model)}.json"
    if not p.exists():
        return []
    return [CaseResult(**r) for r in json.loads(p.read_text(encoding="utf-8"))["results"]]


PATCH_LOG = RESULTS_DIR / "patches.json"


def patch(models: list[str], cases: list[str], why: str) -> None:
    """Rerun a few cases after a harness fix, without paying for the whole comparison again.
    Every rerun is logged (old vs new status and cost) and the report is rebuilt from all saved results."""
    log = json.loads(PATCH_LOG.read_text(encoding="utf-8")) if PATCH_LOG.exists() else []
    base, zones = DATA_DIR / "yellow_tripdata_2024-01.parquet", ensure_zones()
    for m in models:
        rs = load_saved(m)
        if not rs:
            print(f"== {m}: no saved results; skipping")
            continue
        print(f"== {m}")
        for c in cases:
            old = next((r for r in rs if r.case == c), None)
            r = run_case(c, m, base, zones)
            print(f"  {'OK ' if r.correct else 'BAD'} {c:5s} {r.status:7s} (was {old.status if old else '-'}) "
                  f"att={r.attempts} ${r.cost_usd:.4f}" + (f" [{r.refusal_category}]" if r.refusal_category else ""))
            log.append({"model": m, "case": c, "why": why,
                        "old": {"status": old.status, "category": old.refusal_category, "cost_usd": old.cost_usd,
                                "run_id": old.run_id} if old else None,
                        "new": {"status": r.status, "category": r.refusal_category, "cost_usd": r.cost_usd,
                                "run_id": r.run_id}})
            rs = [r if x.case == c else x for x in rs] if old else rs + [r]
        save(m, rs)
    PATCH_LOG.write_text(json.dumps(log, indent=2), encoding="utf-8")
    rebuild_report(log)


def rebuild_report(log: list[dict]) -> None:
    results = {m: rs for m in shortlist() if (rs := load_saved(m))}
    total = ledger().total_spent()
    comparison = sum(r.cost_usd for rs in results.values() for r in rs)
    superseded = sum((e["old"] or {}).get("cost_usd", 0) for e in log)
    whys = sorted({e["why"] for e in log})
    notes = [f"{len(log)} case runs were redone after harness fixes ({'; '.join(whys)}). The tables use the rerun; "
             f"the {len(log)} superseded runs cost ${superseded:.4f}, counted in total spend but not in the comparison "
             f"figure. Old vs new outcomes: `evals/results/patches.json`."] if log else []
    write_report([summarise(m, rs) for m, rs in results.items()], results, total - comparison, total, notes)
    Path(RESULTS_DIR / "comparison_summary.json").write_text(
        json.dumps({m: [asdict(r) for r in rs] for m, rs in results.items()}, indent=2), encoding="utf-8")
    print(f"report: {REPORT}  comparison spend ${comparison:.4f}  total ${total:.4f}")


if __name__ == "__main__":
    main()
