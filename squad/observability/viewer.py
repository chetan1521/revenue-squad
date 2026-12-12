"""Trace viewer: `show` (timeline), `why` (causal chain from the outcome back to queries),
`llm` (what a model saw and said), `sql` (queries by agent)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def _events(run_dir: Path) -> list[dict[str, Any]]:
    return [json.loads(l) for l in (run_dir / "trace.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]


def show(run_dir: Path) -> str:
    out, depth = [], 0
    for e in _events(run_dir):
        t = e["type"]
        if t == "span.start":
            out.append("  " * depth + f"▶ {e['name']}" + (f" (attempt {e.get('attempt')})" if e.get("attempt") else ""))
            depth += 1
        elif t == "span.end":
            depth = max(depth - 1, 0)
            out.append("  " * depth + f"■ {e['name']} {e['status']} {e['duration_ms']}ms")
        elif t == "tool.sql":
            out.append("  " * depth + f"· sql {e['call_id']} [{e['agent']}] {e['purpose']} -> {e.get('rows_returned', e.get('status'))} rows")
        elif t == "tool.llm":
            out.append("  " * depth + f"· llm {e['call_id']} [{e['agent']}] {e['purpose']} {e.get('tokens_in')}/{e.get('tokens_out')} tok "
                                      f"${e.get('cost_usd', 0)} {e.get('status')}")
        elif t == "drift.finding":
            out.append("  " * depth + f"· finding {e['id']} {e['kind']} {e.get('column') or ''} rule={e['rule_action']}")
        elif t == "check":
            out.append("  " * depth + f"· check {e['name']} {'PASS' if e['passed'] else 'FAIL'}")
        elif t == "guardrail":
            out.append("  " * depth + f"! guardrail {e['guardrail']} blocked: {e['blocked']}")
        elif t == "decision":
            out.append("  " * depth + f"◆ decision {e['decision_point']}: " + _decision_brief(e))
        elif t in ("run.start", "run.resume", "run.end", "error"):
            out.append("  " * depth + f"● {t} " + json.dumps({k: v for k, v in e.items() if k not in ("ts", "run_id", "type", "span_id", "input_hashes")}, default=str)[:200])
    return "\n".join(out)


def _decision_brief(e: dict[str, Any]) -> str:
    dp = e["decision_point"]
    if dp == "drift_policy":
        return f"{e['finding_id']} rule={e['rule_action']} model={e.get('proposed_action')} final={e['final_action']}" + (" (model overridden)" if e.get("overridden") else "")
    if dp == "drift_overall":
        return f"proceed={e['proceed']}"
    if dp == "verifier_verdict":
        return f"accept={e['accept']} failed={e['failed']}"
    if dp == "repair_loop":
        return e["action"]
    if dp == "publish_gate":
        return f"publish={e['publish']}"
    if dp == "refusal":
        return f"{e['category']}: {e['reason'][:120]}"
    return ""


def why(run_dir: Path) -> str:
    """Walk back from the final outcome to the checks/findings and the queries they cite."""
    ev = _events(run_dir)
    calls = {e["call_id"]: e for e in ev if e["type"] in ("tool.sql", "tool.llm") and "call_id" in e}
    findings = {e["id"]: e for e in ev if e["type"] == "drift.finding"}
    lines = []
    end = next((e for e in reversed(ev) if e["type"] == "run.end"), None)
    lines.append(f"OUTCOME: {end['status'] if end else 'INCOMPLETE'}")

    def cite(ids: list[str], indent: str) -> None:
        for cid in ids:
            c = calls.get(cid)
            if c and c["type"] == "tool.sql":
                lines.append(f"{indent}← {cid} [{c['agent']}] {c['purpose']}: {c['sql'][:140].replace(chr(10), ' ')}")
                rows = c.get("result_preview")
                blob = run_dir / "blobs" / f"{c.get('result_ref')}.json"
                if c.get("result_ref") and blob.exists():  # full result, so the evidence isn't cut off
                    rows = json.loads(blob.read_text(encoding="utf-8"))["rows"][:12]
                if rows:
                    lines.append(f"{indent}    result: {str(rows)[:400]}")
            elif c:
                lines.append(f"{indent}← {cid} [{c['agent']}] model call {c['purpose']}")

    refusal = next((e for e in reversed(ev) if e["type"] == "decision" and e["decision_point"] == "refusal"), None)
    if refusal:
        lines.append(f"  because: {refusal['category']}: {refusal['reason'][:300]}")
        for e in ev:
            if e["type"] == "decision" and e["decision_point"] == "drift_policy" and e["final_action"] == "STOP":
                f = findings.get(e["finding_id"], {})
                lines.append(f"    ← drift {e['finding_id']} {f.get('kind')} {f.get('column') or ''}: {e['reason'][:200]}")
                for g in e.get("gates", []):
                    if not g["pass"]:
                        lines.append(f"        gate failed: {g['gate']} {g.get('detail', '')}")
                cite(e.get("evidence", []), "        ")
        last_checks = [e for e in ev if e["type"] == "check" and not e["passed"]]
        for c in last_checks[-8:]:
            lines.append(f"    ← check {c['name']} failed: expected {c.get('expected')} got {c.get('actual')}")
            cite(c.get("evidence", []), "        ")
    else:
        gate = next((e for e in reversed(ev) if e["type"] == "decision" and e["decision_point"] == "publish_gate"), None)
        if gate:
            lines.append("  published because every publish gate passed: " + ", ".join(g["gate"] for g in gate["gates"]))
        checks = [e for e in ev if e["type"] == "check"]
        last_attempt_checks = checks[-16:]
        lines.append(f"  ← verifier: {sum(c['passed'] for c in last_attempt_checks)}/{len(last_attempt_checks)} checks passed on the final attempt")
        for c in last_attempt_checks:
            if c["name"] in ("revenue_total", "trip_count_conservation", "llm_review"):
                lines.append(f"    ← {c['name']}: expected {c.get('expected')} actual {c.get('actual')}")
                cite(c.get("evidence", []), "        ")
        for e in ev:
            if e["type"] == "decision" and e["decision_point"] == "drift_policy" and e["final_action"] in ("ADAPT", "WARN"):
                lines.append(f"  ← drift {e['finding_id']} handled: {e['final_action']} — {e['reason'][:160]}")
    return "\n".join(lines)


def llm(run_dir: Path, call_id: str | None = None) -> str:
    calls = [x for x in _events(run_dir) if x["type"] == "tool.llm"]
    if not call_id:
        return "\n".join(f"{x['call_id']} [{x.get('agent')}] {x['purpose']} model={x['model_id']} "
                         f"tokens={x.get('tokens_in')}/{x.get('tokens_out')}" for x in calls) or "(no model calls)"
    e = next((x for x in calls if x["call_id"] == call_id), None)
    if e is None:
        return f"no model call {call_id!r}; calls in this run: {[x['call_id'] for x in calls]}"
    msgs = json.loads((run_dir / "blobs" / f"{e['messages_ref']}.json").read_text(encoding="utf-8"))
    out = [f"{call_id} model={e['model_id']} purpose={e['purpose']} source={e.get('source')} "
           f"tokens={e.get('tokens_in')}/{e.get('tokens_out')} cost=${e.get('cost_usd')}",
           "--- SYSTEM ---", msgs["system"], "--- USER ---", msgs["user"]]
    if e.get("raw_response_ref"):
        resp = json.loads((run_dir / "blobs" / f"{e['raw_response_ref']}.json").read_text(encoding="utf-8"))
        out += ["--- RESPONSE ---", resp["text"]]
    return "\n".join(out)


def sql(run_dir: Path, agent: str | None = None) -> str:
    return "\n\n".join(f"-- {e['call_id']} [{e['agent']}] {e['purpose']} ({e.get('rows_returned')} rows)\n{e['sql']}"
                       for e in _events(run_dir) if e["type"] == "tool.sql" and (agent is None or e["agent"] == agent))
