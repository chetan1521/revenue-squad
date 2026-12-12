"""Model-backed roles for each agent, plus their offline mock responders.

Each role builds a compact prompt (aggregates only; never raw rows), calls LLMClient with a
schema, and converts the validated reply into the agent's typed object.
"""

from __future__ import annotations

import difflib
import json
from typing import Any, Literal

from pydantic import BaseModel, Field

from squad.agents.builder import BuilderInput, reference_sql
from squad.drift.models import Action, Baseline, Finding, Proposal, SourceProfile
from squad.llm.client import LLMClient
from squad.prompts import load_prompt

# ---------------------------------------------------------------- drift analyst


class _ProposalOut(BaseModel):
    finding_id: str
    action: Literal["INFO", "ADAPT", "WARN", "STOP"]
    mapping_to: str | None = None
    rationale: str = ""


class DriftAnalysis(BaseModel):
    proposals: list[_ProposalOut]


def _finding_payload(findings: list[Finding], profile: SourceProfile, baseline: Baseline) -> str:
    items = []
    for f in findings:
        item: dict[str, Any] = {"finding_id": f.id, "kind": f.kind, "column": f.column, "detail": f.detail,
                                "rule_action": f.rule_action.value}
        if f.rule_action == Action.NEEDS_REVIEW and f.column:
            b = baseline.columns.get(f.column)
            item["missing_column_baseline"] = b.model_dump() if b else None
            item["candidates"] = {
                c: {k: getattr(profile.columns[c], k) for k in ("type", "null_rate", "mean", "min", "max")}
                for c in f.candidates if c in profile.columns
            }
        elif f.kind in ("schema_case", "type_change") and f.column:
            # I-10: give the model the same evidence the policy gates use, or a careful
            # model can only say "can't validate" and tighten a safe adaptation to STOP.
            b = baseline.columns.get(f.column)
            physical = f.observed if f.kind == "schema_case" else f.column
            c = profile.columns.get(physical) if isinstance(physical, str) else None
            item["baseline"] = b.model_dump() if b else None
            item["observed_stats"] = (
                {k: getattr(c, k) for k in ("type", "null_rate", "mean", "min", "max")} if c else None)
        items.append(item)
    return json.dumps({"month": profile.month, "findings": items}, default=str)


def make_llm_proposer(client: LLMClient, baseline: Baseline):
    system, version = load_prompt("drift_analyst")

    def proposer(findings: list[Finding], profile: SourceProfile) -> list[Proposal]:
        user = _finding_payload(findings, profile, baseline)
        out, call_id = client.call("profiler", f"drift_analysis (prompt {version})", system, user, DriftAnalysis,
                                   mock_context={"purpose": "drift_analysis", "findings": findings})
        known = {f.id for f in findings}
        return [Proposal(finding_id=p.finding_id, action=Action(p.action), mapping_to=p.mapping_to,
                         rationale=f"[{call_id}] {p.rationale}")
                for p in out.proposals if p.finding_id in known]
    return proposer


def mock_drift_analysis(_purpose: str, ctx: dict) -> str:
    """Offline stand-in: keeps the rule action; maps a missing column to the closest name."""
    props = []
    for f in ctx["findings"]:
        if f.rule_action == Action.NEEDS_REVIEW:
            best = difflib.get_close_matches(f.column, f.candidates, n=1, cutoff=0.0)
            props.append({"finding_id": f.id, "action": "ADAPT", "mapping_to": best[0] if best else None,
                          "rationale": "closest column name (mock)"})
        else:
            props.append({"finding_id": f.id, "action": f.rule_action.value, "mapping_to": None,
                          "rationale": "agrees with rule (mock)"})
    return json.dumps({"proposals": props})


# ---------------------------------------------------------------- builder


class BuilderReply(BaseModel):
    sql: str = Field(min_length=10)
    notes: str = ""


def _builder_user(inp: BuilderInput) -> str:
    parts = [
        f"Target month: {inp.month}",
        f"Contract:\n{inp.contract_summary}",
        "payment_type_label values: " + json.dumps({str(k): v for k, v in inp.payment_labels.items()}),
    ]
    if inp.feedback:
        parts.append("The verifier REJECTED your previous query. Failed checks:\n- " + "\n- ".join(inp.feedback))
        parts.append(f"Your previous query:\n{inp.previous_sql}")
        parts.append("Fix the query so these checks pass.")
    return "\n\n".join(parts)


def make_llm_writer(client: LLMClient):
    system, version = load_prompt("builder")

    def writer(inp: BuilderInput) -> tuple[str, dict]:
        out, call_id = client.call("builder", f"write_sql attempt {inp.attempt} (prompt {version})", system,
                                   _builder_user(inp), BuilderReply,
                                   mock_context={"purpose": "write_sql", "builder_input": inp})
        return out.sql, {"writer": "llm", "llm_call_id": call_id, "notes": out.notes}
    return writer


def mock_write_sql(_purpose: str, ctx: dict) -> str:
    return json.dumps({"sql": reference_sql(ctx["builder_input"]), "notes": "reference query (mock)"})


# ---------------------------------------------------------------- reviewer (verifier's second stage)


class ReviewReply(BaseModel):
    verdict: Literal["ACCEPT", "REJECT"]
    concerns: list[str] = []


def make_llm_reviewer(client: LLMClient):
    system, version = load_prompt("reviewer")

    def reviewer(summary: dict[str, Any]) -> tuple[ReviewReply, str]:
        return client.call("verifier", f"output_review (prompt {version})", system,
                           json.dumps(summary, default=str), ReviewReply,
                           mock_context={"purpose": "output_review"})
    return reviewer


def mock_output_review(_purpose: str, _ctx: Any) -> str:
    return json.dumps({"verdict": "ACCEPT", "concerns": []})


MOCK_RESPONDERS = {
    "drift_analysis": mock_drift_analysis,
    "write_sql": mock_write_sql,
    "output_review": mock_output_review,
}
