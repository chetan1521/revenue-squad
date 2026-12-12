"""Human-readable run log, rendered from trace events.

The trace (`runs/<id>/trace.jsonl`) is the source of truth; this module only renders it, so the
console, `runs/<id>/run.log` and `squad trace log` always show the same thing.

Levels:
  1  normal   every step, what each agent was given, every SQL call (purpose, rows, time, a few
              result rows), every model call (tokens, cost, the answer), drift findings and
              decisions, every verifier check with expected vs actual, publish gates, budget
  2  verbose  + full SQL text, more result rows, the full model prompt (system + user) and response
"""

from __future__ import annotations

import json
import sys
import textwrap
import time
from pathlib import Path
from typing import Any, Callable, TextIO

STEP_TITLES = {
    "ingest": "INGEST: fingerprint inputs",
    "profile": "PROFILE: profiler agent checks the source for drift",
    "build": "BUILD: builder agent writes the revenue SQL",
    "verify": "VERIFY: verifier agent checks the output independently",
    "retry_gate": "RETRY GATE: orchestrator decides retry or escalate",
    "publish": "PUBLISH: gates, then write the outputs",
    "refuse": "REFUSE: write the refusal package",
}
ICON = {True: "✔", False: "✘"}


def _short(v: Any, n: int = 160) -> str:
    s = v if isinstance(v, str) else json.dumps(v, default=str, ensure_ascii=False)
    s = " ".join(s.split())
    return s if len(s) <= n else s[: n - 1] + "…"


def _block(text: str, indent: str) -> list[str]:
    return [indent + line for line in text.rstrip().splitlines()]


def _blob(run_dir: Path | None, ref: str | None) -> Any:
    if not run_dir or not ref:
        return None
    p = run_dir / "blobs" / f"{ref}.json"
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _rows(e: dict, run_dir: Path | None, limit: int) -> list[Any]:
    full = _blob(run_dir, e.get("result_ref"))
    rows = full.get("rows") if isinstance(full, dict) else full
    if not isinstance(rows, list):
        rows = e.get("result_preview") or []
    return rows[:limit]


def render(e: dict[str, Any], level: int = 1, run_dir: Path | None = None) -> list[str]:
    """Lines for one trace event ([] when the event isn't shown at this level)."""
    t = e.get("type")
    I1, I2 = "  ", "      "

    if t == "span.start" and str(e.get("name", "")).startswith("step:"):
        step = e["name"][5:]
        att = f"  (attempt {e['attempt']})" if e.get("attempt") and step in ("build", "verify") else ""
        return ["", f"▶ {STEP_TITLES.get(step, step.upper())}{att}"]
    if t == "span.end" and str(e.get("name", "")).startswith("step:"):
        ok = e.get("status") == "ok"
        return [f"{I1}{'done' if ok else 'FAILED: ' + str(e.get('status'))} in {e.get('duration_ms')} ms"]
    if t in ("span.start", "span.end"):
        return []

    if t == "run.start":
        h = e.get("input_hashes") or {}
        return [f"RUN {e.get('run_id')}  month={e.get('month')}  label={e.get('label')}  model={e.get('model_id')}",
                f"{I1}contract v{e.get('contract_version')}  baseline months {e.get('baseline_months')}",
                f"{I1}input hashes: " + ", ".join(f"{k}={str(v)[:12]}" for k, v in h.items())]
    if t == "run.resume":
        return ["", f"↻ RESUMING: next step(s) {e.get('resumed_at_next')}, attempt {e.get('attempt')}; "
                    "finished steps are not re-run"]

    if t == "context.manifest":
        out = [f"{I1}[{e.get('agent')}] is given: {', '.join(e.get('inputs') or [])}",
               f"{I1}[{e.get('agent')}] is NOT given (context firewall): {', '.join(e.get('excluded_by_policy') or [])}"]
        if e.get("feedback"):
            out.append(f"{I1}[{e.get('agent')}] feedback from the last rejection:")
            out += [f"{I2}- {f}" for f in e["feedback"]]
        return out

    if t == "gateway.view":
        if not e.get("select_list"):
            who = "verifier" if e.get("view") == "candidate" else "agents"
            return [f"{I1}view `{e.get('view')}` registered for the {who}" +
                    (" (the builder's output; the verifier never sees the SQL behind it)" if e.get("view") == "candidate" else "")]
        out = [f"{I1}view `{e.get('view')}` defined for the builder/verifier:"]
        out += [f"{I2}{c}" for c in (e.get("select_list") or [])] if level >= 2 else \
               [f"{I2}{_short(', '.join(e.get('select_list') or []), 220)}"]
        return out

    if t == "tool.sql":
        status = e.get("status")
        head = (f"{I1}SQL {e.get('call_id')} [{e.get('agent')}] {e.get('purpose')}: "
                f"{status}, {e.get('rows_returned')} rows, {e.get('duration_ms')} ms"
                + (" (truncated)" if e.get("truncated") else ""))
        out = [head]
        sql = e.get("sql") or ""
        if level >= 2 or e.get("agent") == "builder" or status != "ok":
            out += _block(sql, I2 + "│ ")
        else:
            out.append(f"{I2}│ {_short(sql, 200)}")
        if status != "ok":
            out.append(f"{I2}error: {e.get('error')}")
        else:
            rows = _rows(e, run_dir, 12 if level >= 2 else 3)
            full = _blob(run_dir, e.get("result_ref"))
            if rows and isinstance(full, dict) and full.get("columns"):
                cols = ", ".join(map(str, full["columns"]))
                out.append(f"{I2}  columns: {cols if level >= 2 else _short(cols, 200)}")
            for r in rows:
                out.append(f"{I2}→ {_short(r, 200)}")
            if (e.get("rows_returned") or 0) > len(rows):
                out.append(f"{I2}→ … {e['rows_returned'] - len(rows)} more rows")
        return out

    if t == "tool.llm":
        out = [f"{I1}MODEL {e.get('call_id')} [{e.get('agent')}] {e.get('purpose')}: {e.get('status')}, "
               f"{e.get('model_id')} ({e.get('source')}), tokens {e.get('tokens_in')} in / {e.get('tokens_out')} out, "
               f"${e.get('cost_usd') or 0:.5f}, {e.get('latency_ms')} ms"
               + (f", RE-ASK of {e['reask_of']}" if e.get("reask_of") else "")]
        b = e.get("budget") or {}
        if b:
            out.append(f"{I2}budget after call: llm_calls {b.get('llm_calls')}, tokens {b.get('tokens')}, "
                       f"cost {b.get('cost_usd')}")
        if level >= 2:
            msgs = _blob(run_dir, e.get("messages_ref")) or {}
            out.append(f"{I2}┌ SYSTEM PROMPT")
            out += _block(msgs.get("system") or "", I2 + "│ ")
            out.append(f"{I2}├ USER MESSAGE (everything the model was shown)")
            out += _block(_pretty(msgs.get("user") or ""), I2 + "│ ")
        resp = _blob(run_dir, e.get("raw_response_ref")) or {}
        text = resp.get("text") if isinstance(resp, dict) else None
        if text is not None:
            if level >= 2:
                out.append(f"{I2}└ RESPONSE")
                out += _block(text, I2 + "  ")
            else:
                out.append(f"{I2}answer: {_short(text, 400)}")
        if e.get("error"):
            out.append(f"{I2}error: {e.get('error')}")
        return out

    if t == "llm.validated":
        if e.get("valid"):
            return [f"{I2}reply parsed as {e.get('schema')}: valid"] if level >= 2 else []
        return [f"{I2}reply NOT valid {e.get('schema')}: {_short(e.get('error'), 300)}"]

    if t == "drift.finding":
        return [f"{I1}FINDING {e.get('id')} {e.get('kind')} on {e.get('column') or '-'}: {e.get('detail')}  "
                f"[rule says {e.get('rule_action')}]"]

    if t == "decision":
        dp = e.get("decision_point")
        if dp == "drift_policy":
            prop = e.get("proposed_action")
            line = (f"{I1}DECISION {e.get('finding_id')}: rule {e.get('rule_action')}"
                    + (f", model proposed {prop}" if prop else "")
                    + f" → FINAL {e.get('final_action')}" + ("  (model OVERRIDDEN)" if e.get("overridden") else ""))
            out = [line, f"{I2}why: {_short(e.get('reason'), 400)}"]
            for g in e.get("gates") or []:
                out.append(f"{I2}gate {g.get('gate') or g.get('name')}: {ICON.get(g.get('pass', g.get('passed')), '?')} "
                           f"{_short({k: v for k, v in g.items() if k not in ('gate', 'name', 'pass', 'passed')}, 200)}")
            return out
        if dp == "drift_overall":
            out = [f"{I1}DRIFT VERDICT: {'PROCEED' if e.get('proceed') else 'STOP'}"]
            for k in ("adaptations", "warnings", "stop_reasons"):
                for x in e.get(k) or []:
                    out.append(f"{I2}{k[:-1]}: {x}")
            moved = {k: v for k, v in (e.get("column_map") or {}).items() if k != v}
            if moved:
                out.append(f"{I2}column map (logical ← physical): {moved}")
            if e.get("casts"):
                out.append(f"{I2}casts: {e['casts']}")
            return out
        if dp == "verifier_verdict":
            return [f"{I1}VERDICT attempt {e.get('attempt')}: {'ACCEPT' if e.get('accept') else 'REJECT'}"
                    + (f"; failed checks: {e.get('failed')}" if e.get("failed") else "")]
        if dp == "repair_loop":
            out = [f"{I1}REPAIR LOOP: {str(e.get('action')).upper()}"
                   + (f" → attempt {e.get('next_attempt')}" if e.get("next_attempt") else "")
                   + (f" after {e.get('attempts')} attempt(s)" if e.get("attempts") else "")
                   + (f" ({e['why']})" if e.get("why") else "")]
            out += [f"{I2}feedback to builder: {f}" for f in e.get("feedback") or []]
            return out
        if dp == "publish_gate":
            out = [f"{I1}PUBLISH GATE: {'PUBLISH' if e.get('publish') else 'BLOCK'}"]
            out += [f"{I2}{ICON.get(g.get('pass'), '?')} {g.get('gate')}" + (f" {g['detail']}" if g.get("detail") else "")
                    for g in e.get("gates") or []]
            return out
        if dp == "refusal":
            return [f"{I1}REFUSAL [{e.get('category')}]: {e.get('reason')}"]
        return [f"{I1}DECISION {dp}: {_short({k: v for k, v in e.items() if k not in ('ts', 'run_id', 'type', 'span_id')}, 300)}"]

    if t == "check":
        ok = e.get("passed")
        line = f"{I1}{ICON.get(ok, '?')} check {e.get('name')} ({e.get('category')})"
        if not ok or level >= 2:
            line += f": expected {_short(e.get('expected'), 120)} | actual {_short(e.get('actual'), 120)}"
            if e.get("detail"):
                line += f" | {_short(e.get('detail'), 200)}"
        elif e.get("expected") is not None and not isinstance(e.get("expected"), (list, dict)):
            line += f": {_short(e.get('actual'), 60)}"
        return [line]

    if t == "guardrail":
        return [f"{I1}⛔ GUARDRAIL {e.get('guardrail')} blocked [{e.get('agent')}] {e.get('call_id')}: "
                f"{_short(e.get('reason') or e.get('detail') or e.get('message'), 300)}"]
    if t == "error":
        return [f"{I1}ERROR in {e.get('step')} [{e.get('category')}]: {e.get('message')}"]

    if t == "run.end":
        b = e.get("budget") or {}
        return ["", f"■ {e.get('status')} in {e.get('duration_s')} s",
                f"{I1}budget used: steps {b.get('steps')}, llm_calls {b.get('llm_calls')}, tokens {b.get('tokens')}, "
                f"cost {b.get('cost_usd')}, wall {b.get('wall_seconds')}, sql per agent {b.get('sql_calls')}"]
    if t == "observability.export":
        return [f"{I1}langfuse export: {e.get('status')}" + (f" ({_short(e.get('reason'), 120)})" if level >= 2 else "")]

    # anything new still shows up rather than silently disappearing
    rest = {k: v for k, v in e.items() if k not in ("ts", "run_id", "type", "span_id")}
    return [f"{I1}{t}: {_short(rest, 300)}"]


def _pretty(text: str) -> str:
    try:
        return json.dumps(json.loads(text), indent=1, ensure_ascii=False, default=str)
    except (ValueError, TypeError):
        return text


def render_run(run_dir: Path, level: int = 1) -> str:
    lines: list[str] = []
    for raw in (run_dir / "trace.jsonl").read_text(encoding="utf-8").splitlines():
        if raw.strip():
            lines += _stamp(json.loads(raw), render(json.loads(raw), level, run_dir))
    return "\n".join(lines)


def _stamp(e: dict, lines: list[str]) -> list[str]:
    if not lines:
        return lines
    ts = time.strftime("%H:%M:%S", time.localtime(e.get("ts", time.time())))
    first = next((i for i, l in enumerate(lines) if l), None)
    return [("" if not l else f"{ts} {l}" if i == first else f"         {l}") for i, l in enumerate(lines)]


class RunLogger:
    """Tracer listener: prints events live at `console_level` and always writes the
    verbose rendering to runs/<id>/run.log."""

    def __init__(self, run_dir: Path, console_level: int = 1, stream: TextIO | None = None):
        self.run_dir = run_dir
        self.console_level = console_level
        self.stream = stream or sys.stdout
        self.file = open(run_dir / "run.log", "a", encoding="utf-8")

    def __call__(self, e: dict[str, Any]) -> None:
        if self.console_level > 0:
            for line in _stamp(e, render(e, self.console_level, self.run_dir)):
                print(line, file=self.stream, flush=True)
        for line in _stamp(e, render(e, 2, self.run_dir)):
            self.file.write(line + "\n")
        self.file.flush()

    def close(self) -> None:
        self.file.close()


def attach(console_level: int = 1) -> Callable[[Any], None]:
    """on_runtime hook for run_squad: subscribe a RunLogger to the run's tracer."""
    def hook(rt: Any) -> None:
        rt.tracer.listeners.append(RunLogger(rt.run_dir, console_level))
    return hook
