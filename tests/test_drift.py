"""M3: drift detection and policy, across every synthetic scenario."""

from __future__ import annotations

import difflib

import pytest

from evals.drift_generator import generate
from evals.scenarios import SCENARIOS
from squad.agents.profiler import ProfilerAgent
from squad.config import load_limits
from squad.contract import load_contract
from squad.drift.baseline import build_baseline
from squad.drift.models import Action, Proposal
from squad.harness.budget import BudgetGovernor
from squad.harness.gateway import SqlGateway
from squad.harness.trace import Tracer


def honest_proposer(findings, profile):
    """Stands in for a sensible model: maps a missing column to the most similar candidate."""
    out = []
    for f in findings:
        if f.rule_action == Action.NEEDS_REVIEW:
            best = difflib.get_close_matches(f.column, f.candidates, n=1, cutoff=0.0)
            out.append(Proposal(finding_id=f.id, action=Action.ADAPT, mapping_to=best[0] if best else None,
                                rationale="closest name"))
    return out


def loosening_proposer(findings, profile):
    """A misbehaving model: tries to wave everything through."""
    out = []
    for f in findings:
        p = Proposal(finding_id=f.id, action=Action.INFO, rationale="looks fine to me")
        if f.rule_action == Action.NEEDS_REVIEW and f.candidates:
            p = Proposal(finding_id=f.id, action=Action.ADAPT, mapping_to=f.candidates[0], rationale="just map it")
        out.append(p)
    return out


@pytest.fixture
def baseline(small_month, zones_csv, tmp_path):
    return build_baseline({"2025-01": small_month}, zones_csv, tmp_path / "bl")


def run_profiler(path, zones, baseline, tmp_path, proposer):
    lim = load_limits()
    tracer = Tracer(tmp_path / f"run_{path.stem}", "t")
    gw = SqlGateway(path, zones, tracer, BudgetGovernor(lim.run, lim.sql, 1.0), lim.sql)
    try:
        return ProfilerAgent(gw, load_contract(), baseline, tracer, proposer).run("2025-01"), tracer
    finally:
        gw.close()


def actions_by_key(result):
    out = {}
    for f, d in zip(result.findings, result.decision.decisions):
        out[f"{f.kind}:{f.column}" if f.column else f.kind] = d.final_action.value
    return out


@pytest.mark.parametrize("sid", list(SCENARIOS))
def test_scenario_outcome_with_honest_model(sid, small_month, zones_csv, baseline, tmp_path):
    s = SCENARIOS[sid]
    path = generate(small_month, sid, tmp_path / "scen")
    r, _ = run_profiler(path, zones_csv, baseline, tmp_path, honest_proposer)
    got = actions_by_key(r)
    for key, action in s.expected_actions.items():
        assert got.get(key) == action, f"{sid}: {key} expected {action}, got {got.get(key)}; all={got}"
    assert r.decision.proceed == (s.expected_status == "PASS"), f"{sid}: {got}"


@pytest.mark.parametrize("sid", [s for s in SCENARIOS if SCENARIOS[s].expected_status == "REFUSED"])
def test_model_cannot_loosen_any_refusal(sid, small_month, zones_csv, baseline, tmp_path):
    path = generate(small_month, sid, tmp_path / "scen")
    r, _ = run_profiler(path, zones_csv, baseline, tmp_path, loosening_proposer)
    assert not r.decision.proceed, f"{sid} was loosened by the model"


def test_needs_review_without_a_proposal_stops(small_month, zones_csv, baseline, tmp_path):
    path = generate(small_month, "D3", tmp_path / "scen")
    r, _ = run_profiler(path, zones_csv, baseline, tmp_path, lambda f, p: [])
    assert not r.decision.proceed


def test_rename_gates_recorded_in_trace(small_month, zones_csv, baseline, tmp_path):
    path = generate(small_month, "D11", tmp_path / "scen")
    r, tracer = run_profiler(path, zones_csv, baseline, tmp_path, honest_proposer)
    dec = [e for e in tracer.events() if e["type"] == "decision" and e.get("decision_point") == "drift_policy"
           and e.get("rule_action") == "NEEDS_REVIEW"]
    assert dec, "rename decision missing from trace"
    failed = [g["gate"] for g in dec[-1]["gates"] if not g["pass"]]
    assert "mean_matches_baseline" in failed


def test_adapted_rename_builds_column_map(small_month, zones_csv, baseline, tmp_path):
    path = generate(small_month, "D3", tmp_path / "scen")
    r, _ = run_profiler(path, zones_csv, baseline, tmp_path, honest_proposer)
    assert r.decision.column_map["fare_amount"] == "fare_amt"


def test_every_finding_is_traced_with_evidence(small_month, zones_csv, baseline, tmp_path):
    path = generate(small_month, "D5", tmp_path / "scen")
    r, tracer = run_profiler(path, zones_csv, baseline, tmp_path, honest_proposer)
    traced = {e["id"] for e in tracer.events() if e["type"] == "drift.finding"}
    assert traced == {f.id for f in r.findings}
    sql_ids = {e["call_id"] for e in tracer.events() if e["type"] == "tool.sql"}
    for f in r.findings:
        assert f.evidence and all(e in sql_ids for e in f.evidence if e), f"{f.id} cites unknown evidence"
