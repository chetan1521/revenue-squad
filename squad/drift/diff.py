"""Compare a source profile with the baseline and the contract. Produces findings with a
rule-based action each. Deterministic: no model involved here."""

from __future__ import annotations

from typing import Any, Callable

from squad.contract import Contract
from squad.drift.models import Action, Baseline, Finding, SourceProfile
from squad.drift.types import FAMILY_TARGET, family_compatible

CastCheck = Callable[[str, str], tuple[int, str]]  # (physical, target type) -> (failures, call_id)


class _Ids:
    def __init__(self) -> None:
        self.n = 0

    def __call__(self) -> str:
        self.n += 1
        return f"F{self.n}"


def schema_findings(profile: SourceProfile, baseline: Baseline, contract: Contract,
                    cast_check: CastCheck) -> tuple[list[Finding], dict[str, str], dict[str, str]]:
    """Resolve each required logical column to a physical column.

    Returns (findings, physical map for resolved columns, casts needed)."""
    new_id = _Ids()
    findings: list[Finding] = []
    phys: dict[str, str] = {}
    casts: dict[str, str] = {}
    present = list(profile.columns)
    lower = {c.lower(): c for c in present}
    known_lower = {k.lower() for k in contract.known_columns}
    unknown = [c for c in present if c.lower() not in known_lower]
    ev = [profile.evidence.get("schema", "")]

    for logical, family in contract.columns.required.items():
        if logical in profile.columns:
            phys[logical] = logical
        elif logical.lower() in lower:
            phys[logical] = lower[logical.lower()]
            findings.append(Finding(id=new_id(), kind="schema_case", column=logical, rule_action=Action.ADAPT,
                                    detail=f"required column found with different case: '{phys[logical]}'",
                                    observed=phys[logical], expected=logical, evidence=ev))
        else:
            findings.append(Finding(
                id=new_id(), kind="schema_missing", column=logical,
                rule_action=Action.NEEDS_REVIEW if unknown else Action.STOP,
                detail=(f"required column '{logical}' missing; unrecognised columns present: {unknown}"
                        if unknown else f"required column '{logical}' missing and no candidate column exists"),
                expected=logical, candidates=unknown, evidence=ev))
            continue

        col = profile.columns[phys[logical]]
        if not family_compatible(col.family, family):
            target = FAMILY_TARGET[family]
            failures, cid = cast_check(phys[logical], target)
            if failures == 0:
                casts[logical] = target
                findings.append(Finding(id=new_id(), kind="type_change", column=logical, rule_action=Action.ADAPT,
                                        detail=f"'{phys[logical]}' is {col.type}, expected {family}; casts losslessly to {target}",
                                        observed=col.type, expected=family, evidence=ev + [cid]))
            else:
                findings.append(Finding(id=new_id(), kind="type_change", column=logical, rule_action=Action.STOP,
                                        detail=f"'{phys[logical]}' is {col.type}, expected {family}; {failures} values fail to cast",
                                        observed=col.type, expected=family, evidence=ev + [cid]))

    for name in contract.columns.known_optional:
        if name in profile.columns:
            if name not in baseline.columns:
                findings.append(Finding(
                    id=new_id(), kind="schema_new_known", column=name, rule_action=Action.ADAPT,
                    detail=f"column '{name}' is new since the baseline; the contract lists it as not part of revenue, "
                           "so it is excluded by definition",
                    observed=profile.columns[name].type, evidence=ev))
            continue
        if name.lower() in lower:
            findings.append(Finding(id=new_id(), kind="schema_case", column=name, rule_action=Action.INFO,
                                    detail=f"optional column present as '{lower[name.lower()]}' (not used for revenue)",
                                    observed=lower[name.lower()], expected=name, evidence=ev))
        elif name in baseline.columns:
            findings.append(Finding(id=new_id(), kind="schema_absent_optional", column=name, rule_action=Action.INFO,
                                    detail=f"optional column '{name}' absent (not used for revenue)", evidence=ev))

    for name in unknown:
        findings.append(Finding(id=new_id(), kind="schema_new", column=name, rule_action=Action.WARN,
                                detail=f"unrecognised column '{name}' ({profile.columns[name].type}); not used by the revenue definition",
                                observed=profile.columns[name].type, evidence=ev))
    return findings, phys, casts


def semantic_findings(sem: dict[str, Any], profile: SourceProfile, baseline: Baseline, contract: Contract,
                      phys: dict[str, str], start_id: int) -> list[Finding]:
    """Findings that need the resolved column map: domains, month boundary, duplicates,
    volume and component statistics."""
    ids = _Ids()
    ids.n = start_id
    th = contract.thresholds
    out: list[Finding] = []
    ev = sem.get("evidence", {})
    n = max(profile.row_count, 1)

    # payment type domain
    counts: dict[str, int] = sem.get("payment_type_counts", {})
    allowed = set(contract.domains.payment_type)
    unknown_codes = {}
    for raw, cnt in counts.items():
        try:
            code = int(float(raw)) if raw not in ("None", "nan") else None
        except ValueError:
            code = None
        if code is None or code not in allowed:
            unknown_codes[raw] = cnt
    if unknown_codes:
        out.append(Finding(id=ids(), kind="domain", column="payment_type", rule_action=Action.STOP,
                           detail=f"payment_type values not in the contract: {unknown_codes} (rows). "
                                  "Money that can't be classified is not reported.",
                           observed=unknown_codes, expected=sorted(allowed),
                           evidence=[ev.get("payment_type_domain", "")]))
    new_known = sorted({int(float(k)) for k in counts if k not in unknown_codes and k not in ("None", "nan")}
                       - set(baseline.payment_types_seen))
    if new_known:
        out.append(Finding(id=ids(), kind="domain", column="payment_type", rule_action=Action.INFO,
                           detail=f"contract payment codes not seen in the reference months: {new_known}",
                           observed=new_known, evidence=[ev.get("payment_type_domain", "")]))

    # vendors
    vend_new = sorted(set(sem.get("vendor_ids", [])) - set(contract.domains.VendorID_known))
    if vend_new:
        out.append(Finding(id=ids(), kind="domain", column="VendorID", rule_action=Action.WARN,
                           detail=f"unknown VendorID values {vend_new}; vendor isn't part of the revenue grain",
                           observed=vend_new, expected=contract.domains.VendorID_known,
                           evidence=[ev.get("vendor_domain", "")]))

    # month boundary
    oom = sem.get("out_of_month_rows")
    if oom is not None and oom > 0:
        share = oom / n
        act = Action.STOP if share > th.out_of_month_share_max else Action.INFO
        out.append(Finding(id=ids(), kind="temporal", column="tpep_pickup_datetime", rule_action=act,
                           detail=f"{oom} rows ({share:.2%}) outside the target month "
                                  + ("exceed the threshold" if act == Action.STOP else "are excluded by the month rule"),
                           observed=round(share, 6), expected=th.out_of_month_share_max,
                           evidence=[ev.get("out_of_month", "")]))

    # duplicates
    dup = sem.get("duplicate_rows", 0)
    if dup > 0:
        share = dup / n
        act = Action.STOP if share > th.duplicate_share_max else Action.WARN
        out.append(Finding(id=ids(), kind="duplicates", rule_action=act,
                           detail=f"{dup} fully duplicated rows ({share:.2%})",
                           observed=round(share, 6), expected=th.duplicate_share_max,
                           evidence=[ev.get("duplicates", "")]))

    # volume
    ratio = profile.row_count / baseline.row_count_mean if baseline.row_count_mean else 1.0
    lo, hi = th.row_count_ratio_range
    if not lo <= ratio <= hi:
        out.append(Finding(id=ids(), kind="volume", rule_action=Action.STOP,
                           detail=f"row count {profile.row_count} is {ratio:.2f}x the baseline mean",
                           observed=profile.row_count, expected=[lo, hi],
                           evidence=[profile.evidence.get("column_stats", "")]))

    # component statistics (unit changes, null-outs)
    cs = sem.get("component_stats", {})
    lo, hi = th.component_mean_ratio_range
    for logical in ("fare_amount", "tip_amount", "total_amount"):
        if logical not in phys or f"mean_{logical}" not in cs:
            continue
        nulls = int(cs.get(f"nulls_{logical}", 0))
        null_rate = nulls / n
        if null_rate > th.required_null_rate_max:
            out.append(Finding(id=ids(), kind="stats", column=logical, rule_action=Action.STOP,
                               detail=f"{logical} null rate {null_rate:.2%} exceeds {th.required_null_rate_max:.2%}",
                               observed=round(null_rate, 6), expected=th.required_null_rate_max,
                               evidence=[ev.get("component_stats", "")]))
            continue
        base = baseline.columns.get(logical)
        mean = cs.get(f"mean_{logical}")
        if base and base.mean_mid and mean is not None:
            r = float(mean) / base.mean_mid
            if not lo <= r <= hi:
                out.append(Finding(id=ids(), kind="stats", column=logical, rule_action=Action.STOP,
                                   detail=f"{logical} mean {float(mean):.2f} is {r:.2f}x the baseline "
                                          f"({base.mean_mid:.2f}); possible unit or meaning change",
                                   observed=round(float(mean), 4), expected=[base.mean_min, base.mean_max],
                                   evidence=[ev.get("component_stats", "")]))

    # required non-component columns: null rate from the raw profile
    for logical in ("tpep_pickup_datetime", "PULocationID", "payment_type"):
        if logical in phys:
            nr = profile.columns[phys[logical]].null_rate
            if nr > th.required_null_rate_max:
                out.append(Finding(id=ids(), kind="stats", column=logical, rule_action=Action.STOP,
                                   detail=f"{logical} null rate {nr:.2%} exceeds {th.required_null_rate_max:.2%}",
                                   observed=nr, expected=th.required_null_rate_max,
                                   evidence=[profile.evidence.get("column_stats", "")]))
    return out
