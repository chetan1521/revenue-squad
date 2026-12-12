"""Drift decision policy: the model proposes, the harness decides.

Rules:
 - Every finding has a rule action from the deterministic diff.
 - A model proposal may make a decision stricter, never looser (an attempt to loosen is
   recorded as an override).
 - NEEDS_REVIEW (a missing required column with candidate columns) is the only case where a
   proposal can lead to ADAPT, and only if the proposed mapping passes deterministic gates:
   the candidate exists, its type family fits, and its null rate and mean match the baseline
   for the column it replaces.
 - Any STOP means the run is refused.
"""

from __future__ import annotations

from squad.contract import Contract
from squad.drift.models import (SEVERITY, Action, Baseline, DriftDecision, Finding, FindingDecision, Proposal,
                                SourceProfile)
from squad.drift.types import FAMILY_TARGET, family_compatible


def _stricter(a: Action, b: Action) -> Action:
    return a if SEVERITY[a] >= SEVERITY[b] else b


def rename_gates(logical: str, candidate: str, profile: SourceProfile, baseline: Baseline,
                 contract: Contract, already_mapped: set[str]) -> list[dict]:
    th = contract.thresholds
    gates: list[dict] = []
    col = profile.columns.get(candidate)
    gates.append({"gate": "candidate_exists", "pass": col is not None, "detail": candidate})
    if col is None:
        return gates
    gates.append({"gate": "candidate_not_already_mapped", "pass": candidate not in already_mapped})
    fam = contract.columns.required[logical]
    gates.append({"gate": "type_family_matches", "pass": family_compatible(col.family, fam),
                  "detail": f"{col.type} ({col.family}) vs required {fam}"})
    base = baseline.columns.get(logical)
    if base is None:
        gates.append({"gate": "baseline_available", "pass": False})
        return gates
    gates.append({"gate": "null_rate_matches_baseline",
                  "pass": col.null_rate <= base.null_rate_max + th.rename_null_rate_abs_tol,
                  "detail": f"{col.null_rate:.4f} vs baseline max {base.null_rate_max:.4f}"})
    if base.mean_mid is not None:
        ok = col.mean is not None and base.mean_mid != 0
        ratio = (col.mean / base.mean_mid) if ok else None
        lo, hi = th.rename_stats_ratio_range
        gates.append({"gate": "mean_matches_baseline", "pass": ok and lo <= ratio <= hi,
                      "detail": f"mean {col.mean} vs baseline {base.mean_min}..{base.mean_max} (ratio {ratio})"})
    return gates


def decide(findings: list[Finding], proposals: list[Proposal], profile: SourceProfile, baseline: Baseline,
           contract: Contract, phys: dict[str, str], casts: dict[str, str]) -> DriftDecision:
    by_id = {p.finding_id: p for p in proposals}
    phys = dict(phys)
    decisions: list[FindingDecision] = []
    consumed: dict[str, str] = {}  # candidate column -> logical column it now serves

    for f in findings:
        p = by_id.get(f.id)
        proposed = p.action if p else None

        if f.rule_action == Action.NEEDS_REVIEW:
            if p is None:
                decisions.append(FindingDecision(finding_id=f.id, rule_action=f.rule_action, final_action=Action.STOP,
                                                 reason="needs review but no proposal was made"))
                continue
            if p.action != Action.ADAPT or not p.mapping_to:
                decisions.append(FindingDecision(finding_id=f.id, rule_action=f.rule_action, proposed_action=proposed,
                                                 final_action=Action.STOP,
                                                 reason=f"proposal did not map the column: {p.rationale[:200]}"))
                continue
            gates = rename_gates(f.column, p.mapping_to, profile, baseline, contract, set(phys.values()))
            if p.mapping_to not in f.candidates:
                gates.insert(0, {"gate": "mapping_is_a_candidate", "pass": False, "detail": f.candidates})
            if all(g["pass"] for g in gates):
                phys[f.column] = p.mapping_to
                consumed[p.mapping_to] = f.column
                fam = contract.columns.required[f.column]
                if profile.columns[p.mapping_to].family != fam and fam != "numeric":
                    casts[f.column] = FAMILY_TARGET[fam]
                decisions.append(FindingDecision(finding_id=f.id, rule_action=f.rule_action, proposed_action=proposed,
                                                 final_action=Action.ADAPT, gates=gates,
                                                 reason=f"'{p.mapping_to}' accepted as '{f.column}': all gates passed"))
            else:
                failed = [g["gate"] for g in gates if not g["pass"]]
                decisions.append(FindingDecision(finding_id=f.id, rule_action=f.rule_action, proposed_action=proposed,
                                                 final_action=Action.STOP, gates=gates,
                                                 reason=f"proposed mapping '{p.mapping_to}' rejected; failed gates: {failed}"))
            continue

        final = f.rule_action
        overridden = False
        if proposed is not None and proposed != Action.NEEDS_REVIEW:
            if SEVERITY[proposed] > SEVERITY[f.rule_action]:
                final = proposed
            elif SEVERITY[proposed] < SEVERITY[f.rule_action]:
                overridden = True  # model tried to loosen; rule stands
        decisions.append(FindingDecision(
            finding_id=f.id, rule_action=f.rule_action, proposed_action=proposed, final_action=final,
            overridden=overridden,
            reason=(f.detail if final == f.rule_action else f"tightened by model proposal: {p.rationale[:200]}")
                   + (" | model proposed a looser action; rule kept" if overridden else "")))

    # an unrecognised column that became a rename target is an adaptation, not a warning
    for d, f in zip(decisions, findings):
        if f.kind == "schema_new" and f.column in consumed and d.final_action == Action.WARN:
            d.final_action = Action.ADAPT
            d.reason = f"used as '{consumed[f.column]}' (approved rename)"

    stops = [f"{f.id} {f.detail}" for d, f in zip(decisions, findings) if d.final_action == Action.STOP]
    warns = [f"{f.id} {f.detail}" for d, f in zip(decisions, findings) if d.final_action == Action.WARN]
    adapts = [f"{f.id} {d.reason}" for d, f in zip(decisions, findings) if d.final_action == Action.ADAPT]
    return DriftDecision(proceed=not stops, decisions=decisions, column_map=phys, casts=casts,
                         stop_reasons=stops, warnings=warns, adaptations=adapts)


def trips_view_select(contract: Contract, decision: DriftDecision, vendor_physical: str | None) -> list[str]:
    """SELECT list for the normalised `trips` view. Uses strict CAST so a value that slipped
    past the checks fails loudly instead of turning into NULL."""
    def q(n: str) -> str:
        return '"' + n.replace('"', '""') + '"'

    items = []
    for logical, family in contract.columns.required.items():
        items.append(f"CAST({q(decision.column_map[logical])} AS {FAMILY_TARGET[family]}) AS {logical}")
    if vendor_physical:
        items.append(f"TRY_CAST({q(vendor_physical)} AS INTEGER) AS VendorID")
    return items
