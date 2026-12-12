"""Publish gate and refusal package. The only code that writes to outputs/ or refusals/."""

from __future__ import annotations

import shutil
import time
from pathlib import Path
from typing import Any

import pandas as pd

from squad import reporting
from squad.config import OUTPUTS_DIR, REFUSALS_DIR, ROOT
from squad.errors import IntegrityError
from squad.harness.integrity import atomic_write_json, atomic_write_text, verify_unchanged
from squad.harness.trace import Tracer, sha256_file

REQUIRED_CHECKS = {
    "output_columns", "grain_unique", "trip_count_conservation", "fare_total", "tip_total", "revenue_total",
    "revenue_row_identity", "gross_billed_total", "negative_trips_total", "no_nulls", "per_payment_type",
    "per_zone_trips", "zone_integrity", "payment_labels", "revenue_per_trip_sanity",
}


def _rel(p: Path) -> str:
    """Repo-relative path for records and traces, so no machine-specific path is stored."""
    try:
        return p.resolve().relative_to(ROOT.resolve()).as_posix()
    except ValueError:
        return p.as_posix()


def _supersede(base: Path, label: str, run_id: str) -> None:
    """Never leave an older result next to a newer, contradicting outcome."""
    d = base / label
    if d.exists():
        dest = base / "_superseded" / f"{label}__{int(time.time())}__{run_id[-8:]}"
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(d), str(dest))


def gate_checks(state: dict[str, Any], input_paths: dict[str, Path]) -> list[dict[str, Any]]:
    v = state.get("verdict") or {}
    names = {c["name"] for c in v.get("checks", [])}
    gates = [
        {"gate": "drift_decision_allows", "pass": bool((state.get("drift") or {}).get("proceed"))},
        {"gate": "verifier_accepted", "pass": bool(v.get("accept"))},
        {"gate": "verdict_is_for_this_output",
         "pass": v.get("candidate_hash") is not None and v.get("candidate_hash") == state.get("candidate_hash")
                 and sha256_file(Path(state["candidate_path"])) == state.get("candidate_hash")},
        {"gate": "all_required_checks_ran", "pass": REQUIRED_CHECKS <= names,
         "detail": sorted(REQUIRED_CHECKS - names)},
    ]
    try:
        verify_unchanged(state["hashes"], input_paths)
        gates.append({"gate": "inputs_unchanged", "pass": True})
    except IntegrityError as e:
        gates.append({"gate": "inputs_unchanged", "pass": False, "detail": str(e)})
    return gates


def publish(state: dict[str, Any], tracer: Tracer, input_paths: dict[str, Path],
            outputs_dir: Path = OUTPUTS_DIR) -> dict[str, Any]:
    gates = gate_checks(state, input_paths)
    tracer.event("decision", decision_point="publish_gate", agent="harness.publish", gates=gates,
                 publish=all(g["pass"] for g in gates))
    if not all(g["pass"] for g in gates):
        failed = [g["gate"] for g in gates if not g["pass"]]
        raise IntegrityError(f"publish gate refused: {failed}")

    df = pd.read_parquet(state["candidate_path"]).sort_values(["pickup_zone_id", "payment_type"])
    money = ["fare_revenue", "tip_revenue", "revenue", "gross_billed"]
    out = df.copy()
    out[money] = out[money].round(2)
    label = state["label"]
    _supersede(outputs_dir, label, state["run_id"])
    d = outputs_dir / label
    atomic_write_text(d / "revenue_by_zone_payment.csv", out.to_csv(index=False))
    atomic_write_json(d / "evidence.json", {
        "run_id": state["run_id"], "month": state["month"], "model_id": state["model_id"],
        "revenue_definition": "fare_amount + tip_amount",
        "totals": {"trips": int(df["trips"].sum()), "revenue": round(float(df["revenue"].sum()), 2),
                   "fare_revenue": round(float(df["fare_revenue"].sum()), 2),
                   "tip_revenue": round(float(df["tip_revenue"].sum()), 2),
                   "gross_billed": round(float(df["gross_billed"].sum()), 2)},
        "verifier_checks": state["verdict"]["checks"],
        "reviewer": state["verdict"].get("reviewer"),
        "publish_gates": gates,
        "drift": {k: state["drift"]["decision"][k] for k in ("adaptations", "warnings", "column_map", "casts")},
        "input_hashes": state["hashes"],
        "attempts": state.get("attempt"),
    })
    atomic_write_text(d / "run_summary.md", reporting.run_summary(state, "PASS", df))
    return {"output_dir": _rel(d), "gates": gates}


def refuse(state: dict[str, Any], tracer: Tracer, refusals_dir: Path = REFUSALS_DIR,
           outputs_dir: Path = OUTPUTS_DIR) -> dict[str, Any]:
    label = state["label"]
    _supersede(outputs_dir, label, state["run_id"])  # a stale PASS must not sit next to a refusal
    _supersede(refusals_dir, label, state["run_id"])
    d = refusals_dir / label
    atomic_write_json(d / "refusal.json", {
        "run_id": state["run_id"], "month": state["month"], "status": "REFUSED",
        "category": state["refusal"]["category"], "reason": state["refusal"]["reason"],
        "step": state["refusal"].get("step"),
        "drift_stop_reasons": ((state.get("drift") or {}).get("decision") or {}).get("stop_reasons", []),
        "failed_checks": [c["name"] for c in (state.get("verdict") or {}).get("checks", []) if not c["passed"]],
        "attempts": state.get("attempt", 0),
    })
    atomic_write_text(d / "escalation.md", reporting.escalation(state))
    tracer.event("decision", decision_point="refusal", agent="harness.publish",
                 category=state["refusal"]["category"], reason=state["refusal"]["reason"])
    return {"refusal_dir": _rel(d)}
