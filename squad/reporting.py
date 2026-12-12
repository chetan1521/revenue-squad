"""Human-readable reports: run_summary.md for every run, escalation.md for refusals."""

from __future__ import annotations

from typing import Any

import pandas as pd

# What a human must decide, by refusal category / drift finding kind.
HUMAN_ACTIONS = {
    "domain": "Classify the unknown code(s). If valid, add them to `domains` in config/contract.yaml with a label; "
              "if not, have the data owner correct the file.",
    "schema_missing": "Identify which column now carries this data (or confirm it was removed). Then add the mapping "
                      "to the contract or have the source fixed.",
    "type_change": "Confirm the new type and how its values should be read; the automatic cast would lose data.",
    "stats": "Confirm the units and meaning of this column with the data owner (for example, dollars vs cents).",
    "temporal": "Confirm this file is the right month and complete; too many rows fall outside it.",
    "duplicates": "Confirm whether the duplicated rows are real trips or a delivery error.",
    "volume": "Confirm the file is complete; its row count is far from the baseline.",
    "repair_exhausted": "The builder couldn't produce an output that passes verification. Inspect the failed checks "
                        "and the builder's attempts in the trace.",
    "review_rejected": "Every reconciliation check passed; only the model reviewer objected. Read its concerns in "
                       "the escalation: if they describe real data behaviour, re-run or publish manually; if they "
                       "describe a real problem, add a deterministic check for it.",
    "no_progress": "The builder repeated the same output after a rejection. Inspect the failed checks in the trace.",
    "budget_exceeded": "A run budget was exceeded. Re-run, or raise the limit in config/limits.yaml if justified.",
    "spend_cap_exceeded": "The LLM spend cap was reached. No more model calls are allowed without a deliberate cap change.",
    "invalid_model_output": "The model returned unusable output. Re-run, or use a different model (--model).",
    "model_call_failed": "The model service failed. Re-run later or with a different model.",
    "integrity_error": "An input file changed during the run. Re-run against a stable copy.",
    "source_unavailable": "The source file couldn't be obtained. Check the month and network access.",
    "guardrail_violation": "An agent attempted a forbidden action. Inspect the guardrail events in the trace.",
    "internal_error": "An unexpected error occurred. Inspect the error event in the trace.",
}


def _md_table(rows: list[dict[str, Any]], cols: list[str]) -> str:
    if not rows:
        return "_none_\n"
    out = "| " + " | ".join(cols) + " |\n|" + "---|" * len(cols) + "\n"
    for r in rows:
        out += "| " + " | ".join(str(r.get(c, "")).replace("|", "/").replace("\n", " ") for c in cols) + " |\n"
    return out


def _drift_rows(state: dict[str, Any]) -> list[dict[str, Any]]:
    d = state.get("drift") or {}
    findings = {f["id"]: f for f in d.get("findings", [])}
    rows = []
    for dec in (d.get("decision") or {}).get("decisions", []):
        f = findings.get(dec["finding_id"], {})
        rows.append({"id": dec["finding_id"], "kind": f.get("kind", ""), "column": f.get("column") or "",
                     "rule": dec["rule_action"], "model": dec.get("proposed_action") or "-",
                     "final": dec["final_action"], "detail": (dec.get("reason") or f.get("detail", ""))[:160]})
    return rows


def _header(state: dict[str, Any], status: str) -> str:
    b = state.get("budget_snapshot", {})
    return (f"| | |\n|---|---|\n| **Month** | {state['month']} |\n| **Label** | {state['label']} |\n"
            f"| **Status** | **{status}** |\n| **Run ID** | `{state['run_id']}` |\n| **Model** | `{state['model_id']}` |\n"
            f"| **Build attempts** | {state.get('attempt', 0)} |\n"
            f"| **Model calls / tokens / cost** | {b.get('llm_calls', ['-'])[0]} / {b.get('tokens', ['-'])[0]} / "
            f"${(b.get('cost_usd', [0])[0] or 0):.4f} |\n")


def run_summary(state: dict[str, Any], status: str, output: pd.DataFrame | None) -> str:
    md = [f"# Run Summary: {state['label']}\n", _header(state, status)]
    if output is not None and len(output):
        trips, rev = int(output["trips"].sum()), float(output["revenue"].sum())
        md.append(f"\n## Result\n\n**Revenue: ${rev:,.2f}** over **{trips:,} trips** "
                  f"(${rev / max(trips, 1):.2f} per trip). Revenue = fare_amount + tip_amount.\n")
        pt = (output.groupby(["payment_type", "payment_type_label"], as_index=False)[["trips", "revenue", "gross_billed"]]
              .sum().sort_values("payment_type"))
        rows = [{"payment_type": int(r.payment_type), "label": r.payment_type_label, "trips": f"{int(r.trips):,}",
                 "revenue": f"${r.revenue:,.2f}", "gross_billed": f"${r.gross_billed:,.2f}"} for r in pt.itertuples()]
        md.append("\n" + _md_table(rows, ["payment_type", "label", "trips", "revenue", "gross_billed"]))
        md.append("\n_Cash revenue is understated: tips are recorded for card payments only._\n")
    md.append("\n## Drift Decisions\n\n" + _md_table(_drift_rows(state), ["id", "kind", "column", "rule", "model", "final", "detail"]))
    v = state.get("verdict") or {}
    if v.get("checks"):
        rows = [{"check": c["name"], "passed": "✅" if c["passed"] else "❌", "expected": c["expected"],
                 "actual": c["actual"], "evidence": ",".join(c.get("evidence", []))} for c in v["checks"]]
        md.append("\n## Verification (final attempt)\n\n" + _md_table(rows, ["check", "passed", "expected", "actual", "evidence"]))
    hist = state.get("attempt_history") or []
    if hist:
        md.append("\n## Repair Loop\n\n" + _md_table(
            [{"attempt": h["attempt"], "verdict": "ACCEPT" if h["accept"] else "REJECT", "failed_checks": ", ".join(h["failed"]) or "-"}
             for h in hist], ["attempt", "verdict", "failed_checks"]))
    md.append("\nFull trace: `trace.jsonl` in the run directory. Explain the outcome with "
              f"`python -m squad trace why {state['run_id']}`.\n")
    return "\n".join(md)


def escalation(state: dict[str, Any]) -> str:
    r = state["refusal"]
    md = [f"# Escalation: {state['label']} was NOT published\n", _header(state, "REFUSED"),
          f"\n## Why\n\n**Category:** `{r['category']}` (step `{r.get('step', '?')}`)\n\n{r['reason']}\n"]
    stops = [row for row in _drift_rows(state) if row["final"] == "STOP"]
    actions = []
    if stops:
        md.append("\n## Blocking Drift Findings\n\n" + _md_table(stops, ["id", "kind", "column", "detail"]))
        actions = sorted({HUMAN_ACTIONS.get(s["kind"], HUMAN_ACTIONS["internal_error"]) for s in stops})
    else:
        actions = [HUMAN_ACTIONS.get(r["category"], HUMAN_ACTIONS["internal_error"])]
    v = state.get("verdict") or {}
    failed = [c for c in v.get("checks", []) if not c["passed"]]
    if failed:
        md.append("\n## Failed Verification Checks (last attempt)\n\n" + _md_table(
            [{"check": c["name"], "expected": c["expected"], "actual": c["actual"]} for c in failed],
            ["check", "expected", "actual"]))
    md.append("\n## What a Human Must Decide\n\n" + "\n".join(f"- {a}" for a in actions) + "\n")
    md.append(f"\n## Evidence\n\nTrace: `runs/{state['run_id']}/trace.jsonl`. "
              f"Causal chain: `python -m squad trace why {state['run_id']}`.\n")
    return "\n".join(md)
