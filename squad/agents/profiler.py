"""Profiler / Drift Sentinel agent.

Judges the input before anyone trusts it:
 1. profile the source with SQL;
 2. diff it against the baseline and contract (deterministic findings);
 3. ask the drift analyst (a model) for proposals on findings rules can't settle alone;
 4. hand findings + proposals to the harness policy, which decides;
 5. with the approved column map, run the semantic checks and decide again.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from squad.contract import Contract
from squad.drift import profile as prof
from squad.drift.diff import schema_findings, semantic_findings
from squad.drift.models import Action, Baseline, DriftDecision, Finding, Proposal, SourceProfile
from squad.harness import policy
from squad.harness.gateway import SqlGateway
from squad.harness.trace import Tracer

# (findings needing a view, profile) -> proposals. The real one calls a model; tests pass stubs.
Proposer = Callable[[list[Finding], SourceProfile], list[Proposal]]


@dataclass
class ProfilerResult:
    profile: SourceProfile
    findings: list[Finding]
    proposals: list[Proposal]
    decision: DriftDecision
    vendor_physical: str | None


def _needs_model(findings: list[Finding]) -> list[Finding]:
    """Only findings that aren't plain INFO go to the model."""
    return [f for f in findings if f.rule_action != Action.INFO]


class ProfilerAgent:
    name = "profiler"

    def __init__(self, gw: SqlGateway, contract: Contract, baseline: Baseline, tracer: Tracer,
                 proposer: Proposer | None = None):
        self.gw = gw
        self.contract = contract
        self.baseline = baseline
        self.tracer = tracer
        self.proposer = proposer

    def _propose(self, findings: list[Finding], profile: SourceProfile) -> list[Proposal]:
        todo = _needs_model(findings)
        if not todo or self.proposer is None:
            return []
        return self.proposer(todo, profile)

    def run(self, month: str) -> ProfilerResult:
        profile = prof.column_stats(self.gw, month)
        cast_check = lambda physical, target: prof.cast_failures(self.gw, physical, target)  # noqa: E731
        s_findings, phys, casts = schema_findings(profile, self.baseline, self.contract, cast_check)
        for f in s_findings:
            self.tracer.event("drift.finding", agent=self.name, **f.model_dump(mode="json"))

        s_props = self._propose(s_findings, profile)
        s_dec = policy.decide(s_findings, s_props, profile, self.baseline, self.contract, phys, dict(casts))
        if not s_dec.proceed:
            self._record_decision(s_dec, s_findings, stage="schema")
            return ProfilerResult(profile, s_findings, s_props, s_dec, None)

        lower = {c.lower(): c for c in profile.columns}
        vendor = lower.get("vendorid")
        sem_phys = dict(s_dec.column_map)
        if vendor:
            sem_phys["VendorID"] = vendor
        sem = prof.semantic_stats(self.gw, sem_phys, s_dec.casts, month)
        m_findings = semantic_findings(sem, profile, self.baseline, self.contract, s_dec.column_map,
                                       start_id=len(s_findings))
        for f in m_findings:
            self.tracer.event("drift.finding", agent=self.name, **f.model_dump(mode="json"))
        m_props = self._propose(m_findings, profile)

        all_findings = s_findings + m_findings
        all_props = s_props + m_props
        final = policy.decide(all_findings, all_props, profile, self.baseline, self.contract, phys, dict(casts))
        self._record_decision(final, all_findings, stage="final")
        return ProfilerResult(profile, all_findings, all_props, final, vendor)

    def _record_decision(self, dec: DriftDecision, findings: list[Finding], stage: str) -> None:
        ev = {f.id: f.evidence for f in findings}
        for d in dec.decisions:
            self.tracer.event("decision", decision_point="drift_policy", stage=stage, agent="harness.policy",
                              evidence=ev.get(d.finding_id, []), **d.model_dump(mode="json"))
        self.tracer.event("decision", decision_point="drift_overall", stage=stage, agent="harness.policy",
                          proceed=dec.proceed, stop_reasons=dec.stop_reasons, warnings=dec.warnings,
                          adaptations=dec.adaptations, column_map=dec.column_map, casts=dec.casts)
