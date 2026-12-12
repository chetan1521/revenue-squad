"""LangGraph orchestration of the squad.

    ingest -> profile -> build -> verify -> publish
                 |         |        |
                 |         v        v
                 |      retry_gate (bounded) -> build
                 v         v
               refuse <----+

- State holds only small, serialisable facts; artefacts (candidate outputs, SQL) are files
  in the run directory, referenced by path and hash.
- A SQLite checkpointer saves state after every node. A killed run resumes from the last
  completed node when started again for the same input (or explicitly with --resume).
- Every node is wrapped: any SquadError or unexpected exception becomes a refusal
  (fail closed). A real kill (KeyboardInterrupt / process death) is not caught.
"""

from __future__ import annotations

import json
import sqlite3
import time
import warnings
from pathlib import Path
from typing import Any, Callable, TypedDict

import pandas as pd

from squad.agents.builder import BuilderAgent, BuilderInput, contract_summary
from squad.agents.profiler import ProfilerAgent
from squad.agents.verifier import VerifierAgent, VerifierInput, sanitised_feedback
from squad.config import CONFIG_DIR, BASELINE_PATH, STATE_DB, load_limits
from squad.contract import CONTRACT_PATH, load_contract
from squad.drift.baseline import load_baseline
from squad.errors import GuardrailViolation, SquadError
from squad.harness import publish as pub
from squad.harness.integrity import atomic_write_json, atomic_write_text, hash_inputs
from squad.harness.trace import sha256_file
from squad.harness.validate import output_schema_errors
from squad.llm.roles import make_llm_proposer, make_llm_reviewer, make_llm_writer
from squad.run_registry import RunRegistry
from squad.runtime import Runtime

import langchain_core  # noqa: E402,F401 - installs its own warning filters first; ours must come after
warnings.filterwarnings("ignore", message=".*allowed_objects.*")
from langgraph.checkpoint.sqlite import SqliteSaver  # noqa: E402
from langgraph.graph import END, START, StateGraph  # noqa: E402


class SquadState(TypedDict, total=False):
    run_id: str
    month: str
    label: str
    model_id: str
    source_path: str
    zones_path: str
    baseline_path: str
    hashes: dict
    drift: dict
    attempt: int
    feedback: list
    previous_sql: str | None
    candidate_path: str
    candidate_hash: str
    verdict: dict | None
    attempt_history: list
    refusal: dict | None
    status: str
    outputs: dict
    budget: dict
    budget_snapshot: dict


def _input_paths(state: dict[str, Any]) -> dict[str, Path]:
    return {"source": Path(state["source_path"]), "zones": Path(state["zones_path"]),
            "contract": CONTRACT_PATH, "baseline": Path(state.get("baseline_path") or BASELINE_PATH),
            "limits": CONFIG_DIR / "limits.yaml"}


def _guard(name: str, rt: Runtime, fn: Callable[[dict, Runtime], dict]) -> Callable[[dict], dict]:
    def node(state: dict) -> dict:
        try:
            rt.budget.charge_step()
            with rt.tracer.span(f"step:{name}", attempt=state.get("attempt", 0)):
                update = fn(state, rt) or {}
        except SquadError as e:
            rt.tracer.event("error", step=name, category=e.category, message=str(e)[:1000])
            update = {"refusal": {"category": e.category, "reason": str(e), "step": name}}
        except Exception as e:  # noqa: BLE001 - fail closed on anything unexpected
            rt.tracer.event("error", step=name, category="internal_error", message=f"{type(e).__name__}: {e}"[:1000])
            update = {"refusal": {"category": "internal_error", "reason": f"{type(e).__name__}: {e}", "step": name}}
        update["budget"] = rt.budget.export()
        update["budget_snapshot"] = rt.budget.snapshot()
        return update
    return node


# ------------------------------------------------------------------ nodes

def ingest(state: dict, rt: Runtime) -> dict:
    hashes = hash_inputs(_input_paths(state))
    rt.tracer.event("run.start", month=state["month"], label=state["label"], model_id=state["model_id"],
                    input_hashes=hashes, contract_version=rt.contract.version,
                    baseline_months=rt.baseline.reference_months)
    return {"hashes": hashes, "attempt": 0, "feedback": [], "attempt_history": [], "verdict": None}


def profile(state: dict, rt: Runtime) -> dict:
    gw = rt.gateway(state)
    proposer = make_llm_proposer(rt.llm(), rt.baseline)
    r = ProfilerAgent(gw, rt.contract, rt.baseline, rt.tracer, proposer).run(state["month"])
    drift = {"proceed": r.decision.proceed, "decision": r.decision.model_dump(mode="json"),
             "findings": [f.model_dump(mode="json") for f in r.findings],
             "profile": r.profile.model_dump(mode="json"), "vendor_physical": r.vendor_physical}
    atomic_write_json(rt.run_dir / "artifacts" / "drift.json", drift)
    if not r.decision.proceed:
        return {"drift": drift, "refusal": {"category": "drift_stop", "step": "profile",
                                            "reason": "Drift that can't be safely handled: " + "; ".join(r.decision.stop_reasons)}}
    rt.apply_drift_decision(drift)
    return {"drift": drift}


def build(state: dict, rt: Runtime) -> dict:
    gw = rt.gateway(state)
    attempt = state.get("attempt", 0) + 1
    inp = BuilderInput(month=state["month"], attempt=attempt, contract_summary=contract_summary(rt.contract),
                       payment_labels=rt.contract.domains.payment_type, feedback=state.get("feedback") or [],
                       previous_sql=state.get("previous_sql"))
    agent = BuilderAgent(gw, rt.tracer, make_llm_writer(rt.llm()))
    art = rt.run_dir / "artifacts"
    try:
        res = agent.run(inp)
    except (GuardrailViolation, SquadError) as e:
        # a broken or forbidden query is a failed attempt, not a crash; it consumes a retry
        if not _is_build_query_error(e):
            raise
        return {"attempt": attempt, "verdict": {"accept": False, "stage": "build", "candidate_hash": None,
                                                 "checks": [{"name": "query_runs", "passed": False, "expected": "a valid query",
                                                             "actual": str(e)[:300], "evidence": []}]},
                "feedback": [f"query_runs failed ({e.category}): {str(e)[:300]}"],
                "previous_sql": getattr(e, "sql", None) or state.get("previous_sql")}
    atomic_write_text(art / f"attempt{attempt}_builder.sql", res.sql)
    cand = art / f"attempt{attempt}_candidate.parquet"
    cand.parent.mkdir(parents=True, exist_ok=True)
    res.output.to_parquet(cand, index=False)
    chash = sha256_file(cand)
    if state.get("candidate_hash") == chash:
        return {"attempt": attempt, "refusal": {"category": "no_progress", "step": "build",
                                                "reason": f"attempt {attempt} produced the same output as the rejected attempt {attempt - 1}"}}
    update = {"attempt": attempt, "candidate_path": str(cand), "candidate_hash": chash, "previous_sql": res.sql,
              "verdict": None}
    errs = output_schema_errors(res.output, rt.contract)
    if errs:
        rt.tracer.event("check", agent="harness.validate", name="output_schema", passed=False, actual=errs)
        update["verdict"] = {"accept": False, "stage": "build", "candidate_hash": chash,
                             "checks": [{"name": "output_columns", "passed": False, "expected": list(rt.contract.output.columns),
                                         "actual": errs, "evidence": [res.call_id]}]}
        # schema errors name columns and types only; they reveal nothing about the verifier's numbers
        update["feedback"] = [f"output_schema failed (schema): {e}" for e in errs]
    return update


def _is_build_query_error(e: Exception) -> bool:
    return isinstance(e, GuardrailViolation) or str(e).startswith("SQL error")


def verify(state: dict, rt: Runtime) -> dict:
    gw = rt.gateway(state)
    gw.register_candidate(pd.read_parquet(state["candidate_path"]))
    v = VerifierAgent(gw, rt.tracer, reviewer=make_llm_reviewer(rt.llm())).run(
        VerifierInput(month=state["month"], contract=rt.contract))
    verdict = {"accept": v.accept, "stage": "verify", "candidate_hash": state["candidate_hash"],
               "checks": [{"name": c.name, "category": c.category, "passed": c.passed, "expected": c.expected,
                           "actual": c.actual, "detail": c.detail, "evidence": c.evidence} for c in v.checks],
               "reviewer": v.reviewer}
    atomic_write_json(rt.run_dir / "artifacts" / f"attempt{state['attempt']}_verdict.json", verdict)
    rt.tracer.event("decision", decision_point="verifier_verdict", agent="verifier", accept=v.accept,
                    failed=[c.name for c in v.failed], attempt=state["attempt"])
    hist = list(state.get("attempt_history") or []) + [{"attempt": state["attempt"], "accept": v.accept,
                                                        "failed": [c.name for c in v.failed]}]
    return {"verdict": verdict, "feedback": sanitised_feedback(v), "attempt_history": hist}


def retry_gate(state: dict, rt: Runtime) -> dict:
    max_attempts = rt.limits.run["max_build_attempts"]
    failed = [c["name"] for c in (state.get("verdict") or {}).get("checks", []) if not c["passed"]]
    if (state.get("verdict") or {}).get("stage") == "build":
        hist = list(state.get("attempt_history") or []) + [{"attempt": state["attempt"], "accept": False, "failed": failed}]
    else:
        hist = state.get("attempt_history") or []
    if failed == ["llm_review"]:
        # I-11: every deterministic check passed and only the model reviewer objected. Rebuilding
        # can't change correct numbers, so retrying just burns attempts. Escalate with the concerns.
        concerns = ((state.get("verdict") or {}).get("reviewer") or {}).get("concerns") or []
        rt.tracer.event("decision", decision_point="repair_loop", agent="orchestrator", action="escalate",
                        attempts=state["attempt"], failed=failed, why="reviewer-only rejection; rebuild can't help")
        return {"attempt_history": hist, "refusal": {
            "category": "review_rejected", "step": "retry_gate",
            "reason": "all deterministic checks passed but the model reviewer rejected the output: "
                      + ("; ".join(concerns) if concerns else "(no concerns given)")}}
    if state["attempt"] >= max_attempts:
        rt.tracer.event("decision", decision_point="repair_loop", agent="orchestrator", action="escalate",
                        attempts=state["attempt"], failed=failed)
        return {"attempt_history": hist, "refusal": {
            "category": "repair_exhausted", "step": "retry_gate",
            "reason": f"verification still failing after {state['attempt']} build attempts; failed checks: {failed}"}}
    rt.tracer.event("decision", decision_point="repair_loop", agent="orchestrator", action="retry",
                    next_attempt=state["attempt"] + 1, feedback=state.get("feedback"))
    return {"attempt_history": hist}


def publish_node(state: dict, rt: Runtime) -> dict:
    out = pub.publish({**state, "budget_snapshot": rt.budget.snapshot()}, rt.tracer, _input_paths(state),
                      outputs_dir=rt.outputs_dir)
    return {"status": "PASS", "outputs": out}


def refuse_node(state: dict, rt: Runtime) -> dict:
    out = pub.refuse({**state, "budget_snapshot": rt.budget.snapshot()}, rt.tracer,
                     refusals_dir=rt.refusals_dir, outputs_dir=rt.outputs_dir)
    return {"status": "REFUSED", "outputs": out}


# ------------------------------------------------------------------ graph

def build_graph(rt: Runtime, checkpointer: SqliteSaver):
    g = StateGraph(SquadState)
    for name, fn in [("ingest", ingest), ("profile", profile), ("build", build), ("verify", verify),
                     ("retry_gate", retry_gate), ("publish", publish_node)]:
        g.add_node(name, _guard(name, rt, fn))
    g.add_node("refuse", _guard("refuse", rt, refuse_node))

    def ok_or_refuse(nxt: str):
        return lambda s: "refuse" if s.get("refusal") else nxt

    def after_build(s: dict) -> str:
        if s.get("refusal"):
            return "refuse"
        v = s.get("verdict") or {}
        return "retry_gate" if v.get("stage") == "build" and not v.get("accept") else "verify"

    def after_verify(s: dict) -> str:
        if s.get("refusal"):
            return "refuse"
        return "publish" if (s.get("verdict") or {}).get("accept") else "retry_gate"

    g.add_edge(START, "ingest")
    g.add_conditional_edges("ingest", ok_or_refuse("profile"), ["profile", "refuse"])
    g.add_conditional_edges("profile", ok_or_refuse("build"), ["build", "refuse"])
    g.add_conditional_edges("build", after_build, ["verify", "retry_gate", "refuse"])
    g.add_conditional_edges("verify", after_verify, ["publish", "retry_gate", "refuse"])
    g.add_conditional_edges("retry_gate", ok_or_refuse("build"), ["build", "refuse"])
    g.add_conditional_edges("publish", lambda s: "refuse" if s.get("refusal") else END, ["refuse", END])
    g.add_edge("refuse", END)
    return g.compile(checkpointer=checkpointer)


def run_squad(month: str, source: Path, zones: Path, model_id: str | None = None, label: str | None = None,
              fresh: bool = False, resume_run_id: str | None = None, state_db: Path = STATE_DB,
              runs_dir: Path | None = None, outputs_dir: Path | None = None, refusals_dir: Path | None = None,
              provider_override: Any = None, baseline_path: Path = BASELINE_PATH,
              on_runtime: Callable[[Runtime], None] | None = None) -> dict[str, Any]:
    limits = load_limits()
    model_id = model_id or limits.llm["default_model"]
    label = label or month
    contract, baseline = load_contract(), load_baseline(baseline_path)
    registry = RunRegistry(state_db)
    source_hash = sha256_file(source)[:16]
    run_id = resume_run_id or (None if fresh else registry.find_resumable(label, source_hash, model_id))
    resuming = run_id is not None
    if not resuming:
        run_id = f"{label}_{time.strftime('%Y%m%dT%H%M%S')}_{source_hash[:6]}"
        registry.start(run_id, month, label, source_hash, model_id)

    rt_kwargs = {k: v for k, v in {"runs_dir": runs_dir, "outputs_dir": outputs_dir,
                                    "refusals_dir": refusals_dir}.items() if v is not None}
    rt = Runtime(run_id=run_id, model_id=model_id, contract=contract, baseline=baseline, limits=limits,
                 provider_override=provider_override, **rt_kwargs)
    if on_runtime:
        on_runtime(rt)
    saver = SqliteSaver(sqlite3.connect(state_db, check_same_thread=False))
    graph = build_graph(rt, saver)
    cfg = {"configurable": {"thread_id": run_id}, "recursion_limit": limits.run["max_steps"] * 2}
    started = time.time()
    try:
        if resuming:
            prior = graph.get_state(cfg)
            rt.budget.restore(prior.values.get("budget"))
            rt.tracer.event("run.resume", resumed_at_next=list(prior.next),
                            attempt=prior.values.get("attempt"), had_drift_decision="drift" in prior.values)
            final = graph.invoke(None, cfg)
        else:
            final = graph.invoke({"run_id": run_id, "month": month, "label": label, "model_id": model_id,
                                  "source_path": str(source), "zones_path": str(zones),
                                  "baseline_path": str(baseline_path)}, cfg)
    finally:
        rt.close()
    status = final.get("status", "INCOMPLETE")
    registry.finish(run_id, status)
    registry.close()
    record = {"run_id": run_id, "month": month, "label": label, "model_id": model_id, "status": status,
              "resumed": resuming, "duration_s": round(time.time() - started, 2),
              "refusal": final.get("refusal"), "attempts": final.get("attempt"),
              "budget": rt.budget.snapshot(), "input_hashes": final.get("hashes"), "outputs": final.get("outputs")}
    atomic_write_json(rt.run_dir / "run.json", record)
    rt.tracer.event("run.end", status=status, duration_s=record["duration_s"], budget=record["budget"])
    _export_observability(rt)
    return record


def _export_observability(rt: Runtime) -> None:
    try:
        from squad.observability.langfuse_export import export_run
        export_run(rt.run_dir)
    except Exception as e:  # noqa: BLE001 - export is optional and must never affect a run
        rt.tracer.event("observability.export", status="skipped", reason=f"{type(e).__name__}: {str(e)[:200]}")


def load_run(run_dir: Path) -> dict[str, Any]:
    return json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
