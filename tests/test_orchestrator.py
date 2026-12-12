"""M5/M6: the LangGraph squad end to end, offline, with scripted mock models."""

from __future__ import annotations

import json
import re

import pytest

from evals.builder_mutations import MUTATIONS
from evals.drift_generator import generate
from squad.agents.builder import reference_sql
from squad.drift.baseline import build_baseline, save_baseline
from squad.harness.ledger import SpendLedger
from squad.harness.publish import gate_checks
from squad.llm.providers import MockProvider
from squad.llm.roles import mock_drift_analysis, mock_output_review
from squad.orchestrator import run_squad


def responders(write_sql=None, review=None, drift=None):
    def default_sql(_p, ctx):
        return json.dumps({"sql": reference_sql(ctx["builder_input"]), "notes": "ok"})
    return {"write_sql": write_sql or default_sql, "output_review": review or mock_output_review,
            "drift_analysis": drift or mock_drift_analysis}


def sql_sequence(*makers):
    """write_sql responder that returns a different query per attempt (last one repeats)."""
    calls = {"n": 0}

    def resp(_p, ctx):
        i = min(calls["n"], len(makers) - 1)
        calls["n"] += 1
        return json.dumps({"sql": makers[i](ctx["builder_input"]), "notes": f"attempt {calls['n']}"})
    return resp


def good(inp):
    return reference_sql(inp)


def mutant(mid):
    return lambda inp: MUTATIONS[mid].apply(reference_sql(inp))


@pytest.fixture
def env(tmp_path, small_month, zones_csv):
    bl = tmp_path / "baseline.json"
    save_baseline(build_baseline({"2025-01": small_month}, zones_csv, tmp_path / "bl"), bl)
    return {"tmp": tmp_path, "source": small_month, "zones": zones_csv, "baseline": bl}


def run(env, provider=None, source=None, label="t", **kw):
    t = env["tmp"]
    return run_squad("2025-01", source or env["source"], env["zones"], model_id="mock", label=label,
                     state_db=t / "state.db", runs_dir=t / "runs", outputs_dir=t / "outputs",
                     refusals_dir=t / "refusals", baseline_path=env["baseline"],
                     provider_override=provider or MockProvider(responders()), **kw)


def events(env, rec):
    p = env["tmp"] / "runs" / rec["run_id"] / "trace.jsonl"
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def test_clean_run_passes_and_publishes(env):
    rec = run(env)
    assert rec["status"] == "PASS" and rec["attempts"] == 1
    out = env["tmp"] / "outputs" / "t"
    assert (out / "revenue_by_zone_payment.csv").exists()
    ev = json.loads((out / "evidence.json").read_text())
    assert all(g["pass"] for g in ev["publish_gates"])
    assert "Revenue:" in (out / "run_summary.md").read_text(encoding="utf-8")


def test_drift_refusal_writes_escalation_and_no_output(env):
    src = generate(env["source"], "D5", env["tmp"] / "scen")
    rec = run(env, source=src, label="d5")
    assert rec["status"] == "REFUSED" and rec["refusal"]["category"] == "drift_stop"
    assert not (env["tmp"] / "outputs" / "d5").exists()
    esc = (env["tmp"] / "refusals" / "d5" / "escalation.md").read_text(encoding="utf-8")
    assert "payment_type" in esc and "What a Human Must Decide" in esc


def test_repair_loop_fixes_a_wrong_builder(env):
    rec = run(env, MockProvider(responders(write_sql=sql_sequence(mutant("M1"), good))))
    assert rec["status"] == "PASS" and rec["attempts"] == 2
    ev = events(env, rec)
    retry = [e for e in ev if e["type"] == "decision" and e["decision_point"] == "repair_loop"]
    assert retry and retry[0]["action"] == "retry"
    for line in retry[0]["feedback"]:
        assert not re.search(r"\d", line), "feedback leaked a number to the builder"


def test_repair_loop_is_bounded_then_escalates(env):
    rec = run(env, MockProvider(responders(write_sql=sql_sequence(mutant("M1"), mutant("M2"), mutant("M6"), mutant("M9")))))
    assert rec["status"] == "REFUSED" and rec["refusal"]["category"] == "repair_exhausted"
    assert rec["attempts"] == 3


def test_no_progress_stops_early(env):
    rec = run(env, MockProvider(responders(write_sql=sql_sequence(mutant("M1")))))
    assert rec["status"] == "REFUSED" and rec["refusal"]["category"] == "no_progress"
    assert rec["attempts"] == 2


def test_reviewer_can_tighten_but_never_loosen(env):
    reject = lambda _p, _c: json.dumps({"verdict": "REJECT", "concerns": ["suspicious"]})  # noqa: E731
    rec = run(env, MockProvider(responders(review=reject)))
    assert rec["status"] == "REFUSED"
    # I-11: a reviewer-only rejection escalates at once; rebuilding correct SQL can't change the numbers
    assert rec["refusal"]["category"] == "review_rejected" and rec["attempts"] == 1
    assert "suspicious" in rec["refusal"]["reason"]
    accept_everything = lambda _p, _c: json.dumps({"verdict": "ACCEPT", "concerns": []})  # noqa: E731
    rec2 = run(env, MockProvider(responders(write_sql=sql_sequence(mutant("M6")), review=accept_everything)), label="t2")
    assert rec2["status"] == "REFUSED", "reviewer acceptance must not override failed checks"


def test_invalid_model_output_fails_closed(env):
    rec = run(env, MockProvider(responders(write_sql=lambda _p, _c: "I think the answer is 42")))
    assert rec["status"] == "REFUSED" and rec["refusal"]["category"] == "invalid_model_output"
    llm = [e for e in events(env, rec) if e["type"] == "tool.llm"]
    assert len(llm) == 2 and llm[1]["reask_of"] == llm[0]["call_id"]


def test_spend_cap_blocks_calls_and_refuses(env):
    def tiny_cap(rt):
        rt.model_id = "us.anthropic.claude-haiku-5-5"  # priced model so worst-case cost > 0
        rt.ledger = SpendLedger(env["tmp"] / "ledger.jsonl", hard_cap_usd=0.0001, working_cap_usd=0.00001)
    rec = run(env, on_runtime=tiny_cap)
    assert rec["status"] == "REFUSED" and rec["refusal"]["category"] == "spend_cap_exceeded"


def test_guardrail_violation_counts_as_failed_attempt(env):
    rec = run(env, MockProvider(responders(write_sql=sql_sequence(lambda inp: "DROP TABLE zones", good))))
    assert rec["status"] == "PASS" and rec["attempts"] == 2
    assert any(e["type"] == "guardrail" for e in events(env, rec))


def test_kill_mid_run_then_resume_skips_finished_steps(env):
    state = {"killed": False}

    def review_then_die(_p, _c):
        if not state["killed"]:
            state["killed"] = True
            raise KeyboardInterrupt("simulated kill during verification")
        return json.dumps({"verdict": "ACCEPT", "concerns": []})

    provider = MockProvider(responders(review=review_then_die))
    with pytest.raises(KeyboardInterrupt):
        run(env, provider)
    rec = run(env, provider)  # same label + source + model: resumes
    assert rec["resumed"] and rec["status"] == "PASS"
    starts = [e["name"] for e in events(env, rec) if e["type"] == "span.start"]
    assert starts.count("step:profile") == 1, "profile was redone after resume"
    assert starts.count("step:build") == 1, "build was redone after resume"
    assert starts.count("step:verify") == 2  # interrupted once, then completed


def test_publish_gate_detects_changed_inputs(env, tmp_path):
    rec = run(env)
    state = {"drift": {"proceed": True}, "verdict": {"accept": True, "candidate_hash": "x", "checks": []},
             "candidate_hash": "y", "candidate_path": str(env["source"]), "hashes": {"source": "0" * 64}}
    gates = {g["gate"]: g["pass"] for g in gate_checks(state, {"source": env["source"]})}
    assert not gates["verdict_is_for_this_output"] and not gates["inputs_unchanged"]
    assert not gates["all_required_checks_ran"]
    assert rec["status"] == "PASS"


# ------------------------------------------------------------------ live run log

def test_run_log_shows_each_agent_step_by_step(env, capsys):
    from squad.observability.console import attach
    rec = run(env, MockProvider(responders(write_sql=sql_sequence(mutant("M6"), good))), on_runtime=attach(1))
    assert rec["status"] == "PASS" and rec["attempts"] == 2
    console = capsys.readouterr().out
    for expected in ("▶ PROFILE", "▶ BUILD", "▶ VERIFY", "[builder] is given", "is NOT given (context firewall)",
                     "MODEL l", "SQL c", "✘ check", "REPAIR LOOP: RETRY", "PUBLISH GATE: PUBLISH", "■ PASS"):
        assert expected in console, expected
    log = (env["tmp"] / "runs" / rec["run_id"] / "run.log").read_text(encoding="utf-8")
    assert "┌ SYSTEM PROMPT" in log and "└ RESPONSE" in log, "run.log always has full prompts and replies"


def test_quiet_run_still_writes_the_full_log(env, capsys):
    from squad.observability.console import attach
    rec = run(env, on_runtime=attach(0))
    assert capsys.readouterr().out == ""
    assert "USER MESSAGE" in (env["tmp"] / "runs" / rec["run_id"] / "run.log").read_text(encoding="utf-8")


def test_every_committed_trace_renders_at_both_levels():
    from pathlib import Path
    from squad.observability.console import render_run
    root = Path(__file__).resolve().parents[1] / "traces"
    dirs = [d for d in root.iterdir() if (d / "trace.jsonl").exists()]
    assert dirs
    for d in dirs:
        for level in (1, 2):
            assert render_run(d, level).strip()
