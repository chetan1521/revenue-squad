"""Verifier agent: independent check of the builder's output.

Inputs (typed, enforced): the contract, the target month, and the `candidate` table.
It never receives the builder's SQL, prompts, notes or retry history.
Every control figure is computed with the verifier's own queries, deliberately shaped
differently from the builder's (date_trunc month filter, separate component sums,
per-dimension reconciliations), so the two can't share a bug by sharing a query.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from pydantic import BaseModel

from squad.contract import Contract
from squad.harness.gateway import SqlGateway
from squad.harness.trace import Tracer

AGENT = "verifier"


class VerifierInput(BaseModel):
    """Everything the verifier may know. No field exists for any builder artefact."""
    month: str
    contract: Contract


@dataclass
class CheckResult:
    name: str
    category: str
    passed: bool
    expected: Any = None
    actual: Any = None
    detail: str = ""
    evidence: list[str] = field(default_factory=list)


@dataclass
class Verdict:
    accept: bool
    checks: list[CheckResult]
    reviewer: dict[str, Any] = field(default_factory=dict)

    @property
    def failed(self) -> list[CheckResult]:
        return [c for c in self.checks if not c.passed]


# Fixed, number-free hints passed back to the builder. Expected values are never shared.
FEEDBACK_HINTS = {
    "output_columns": "output columns must match the contract's output columns exactly",
    "grain_unique": "there must be exactly one row per (pickup_zone_id, payment_type)",
    "trip_count_conservation": "total trips must equal the in-scope source rows; check the month filter, joins and filters",
    "fare_total": "fare_revenue must be the sum of fare_amount over in-scope trips",
    "tip_total": "tip_revenue must be the sum of tip_amount over in-scope trips",
    "revenue_total": "revenue must equal fare_amount + tip_amount summed over in-scope trips, nothing else",
    "revenue_row_identity": "on every row, revenue must equal fare_revenue + tip_revenue",
    "gross_billed_total": "gross_billed must be the sum of total_amount",
    "negative_trips_total": "negative_amount_trips counts trips with fare_amount < 0 or tip_amount < 0",
    "per_payment_type": "per-payment-type trips and revenue don't reconcile; check payment_type grouping and codes",
    "per_zone_trips": "per-zone trip counts don't reconcile; group by the pickup zone (PULocationID)",
    "zone_integrity": "every pickup_zone_id must exist in zones, with that zone's borough and zone name",
    "payment_labels": "payment_type_label must follow the contract's payment type labels",
    "no_nulls": "trips and revenue must never be null",
    "revenue_per_trip_sanity": "revenue per trip is outside the plausible range; check units and the formula",
    "llm_review": "an independent reviewer found the output implausible",
}


def sanitised_feedback(verdict: Verdict) -> list[str]:
    return [f"{c.name} failed ({c.category}): {FEEDBACK_HINTS.get(c.name, 'see contract')}" for c in verdict.failed]


class VerifierAgent:
    name = "verifier"

    def __init__(self, gw: SqlGateway, tracer: Tracer, reviewer=None):
        """`reviewer`: optional model-backed second stage, called only when every deterministic
        check passes. It can add a rejection; it can never remove one."""
        self.gw = gw
        self.tracer = tracer
        self.reviewer = reviewer

    def _q(self, sql: str, purpose: str):
        return self.gw.query(AGENT, sql, purpose)

    def run(self, inp: VerifierInput) -> Verdict:
        self.tracer.event("context.manifest", agent=self.name, inputs=sorted(VerifierInput.model_fields) + ["candidate (table)"],
                          excluded_by_policy=["builder_sql", "builder_prompt", "builder_notes", "retry_history",
                                              "profiler_reasoning"])
        c = inp.contract
        tol = c.thresholds.reconcile_abs_tol
        scope = (f"(SELECT * FROM trips WHERE date_trunc('month', tpep_pickup_datetime) = DATE '{inp.month}-01')")
        checks: list[CheckResult] = []

        # 1. output columns
        r = self._q("SELECT * FROM candidate LIMIT 0", "candidate columns")
        want, got = list(c.output.columns), r.columns
        checks.append(CheckResult("output_columns", "schema", set(want) == set(got), want, got, evidence=[r.call_id]))
        if set(want) != set(got):
            return Verdict(False, checks)  # other checks would only error

        # 2. control totals from the source (verifier's own query)
        ctl_r = self._q(f"SELECT count(*) AS trips, sum(fare_amount) AS fare, sum(tip_amount) AS tip, "
                        f"sum(total_amount) AS gross, count(*) FILTER (WHERE fare_amount < 0 OR tip_amount < 0) AS neg "
                        f"FROM {scope}", "control totals from source")
        out_r = self._q("SELECT sum(trips) AS trips, sum(fare_revenue) AS fare, sum(tip_revenue) AS tip, "
                        "sum(revenue) AS revenue, sum(gross_billed) AS gross, sum(negative_amount_trips) AS neg, "
                        "count(*) FILTER (WHERE revenue IS NULL OR trips IS NULL) AS nulls, "
                        "count(*) - count(DISTINCT (pickup_zone_id, payment_type)) AS dup_groups, "
                        "max(abs(revenue - (fare_revenue + tip_revenue))) AS max_row_gap "
                        "FROM candidate", "candidate totals")
        ctl, out = ctl_r.as_records()[0], out_r.as_records()[0]
        ev = [ctl_r.call_id, out_r.call_id]

        def money(name, exp, act, cat="reconciliation"):
            exp = float(exp or 0.0)
            act = float(act or 0.0)
            checks.append(CheckResult(name, cat, abs(exp - act) <= tol, round(exp, 4), round(act, 4),
                                      f"tolerance {tol}", ev))

        checks.append(CheckResult("grain_unique", "grain", int(out["dup_groups"]) == 0, 0, int(out["dup_groups"]), evidence=ev))
        checks.append(CheckResult("trip_count_conservation", "reconciliation", int(out["trips"] or 0) == int(ctl["trips"]),
                                  int(ctl["trips"]), int(out["trips"] or 0), evidence=ev))
        money("fare_total", ctl["fare"], out["fare"])
        money("tip_total", ctl["tip"], out["tip"])
        money("revenue_total", (ctl["fare"] or 0) + (ctl["tip"] or 0), out["revenue"])
        gap = float(out["max_row_gap"] or 0.0)
        checks.append(CheckResult("revenue_row_identity", "formula", gap <= tol, 0.0, round(gap, 6), evidence=ev))
        money("gross_billed_total", ctl["gross"], out["gross"])
        checks.append(CheckResult("negative_trips_total", "reconciliation", int(out["neg"] or 0) == int(ctl["neg"]),
                                  int(ctl["neg"]), int(out["neg"] or 0), evidence=ev))
        checks.append(CheckResult("no_nulls", "completeness", int(out["nulls"]) == 0, 0, int(out["nulls"]), evidence=ev))

        # 3. per payment type
        r = self._q(f"""WITH s AS (SELECT payment_type, count(*) AS trips, sum(fare_amount) + sum(tip_amount) AS revenue
                                   FROM {scope} GROUP BY 1),
                         o AS (SELECT payment_type, sum(trips) AS trips, sum(revenue) AS revenue FROM candidate GROUP BY 1)
                       SELECT count(*) FROM s FULL OUTER JOIN o USING (payment_type)
                       WHERE s.trips IS DISTINCT FROM o.trips OR abs(coalesce(s.revenue, 0) - coalesce(o.revenue, 0)) > {tol}""",
                    "per payment type reconciliation")
        checks.append(CheckResult("per_payment_type", "reconciliation", r.scalar() == 0, 0, r.scalar(),
                                  "payment types whose trips or revenue differ", [r.call_id]))

        # 4. per zone trips
        r = self._q(f"""WITH s AS (SELECT PULocationID AS z, count(*) AS trips FROM {scope} GROUP BY 1),
                         o AS (SELECT pickup_zone_id AS z, sum(trips) AS trips FROM candidate GROUP BY 1)
                       SELECT count(*) FROM s FULL OUTER JOIN o USING (z) WHERE s.trips IS DISTINCT FROM o.trips""",
                    "per zone trip reconciliation")
        checks.append(CheckResult("per_zone_trips", "reconciliation", r.scalar() == 0, 0, r.scalar(),
                                  "zones whose trip counts differ", [r.call_id]))

        # 5. zone integrity
        r = self._q("""SELECT count(*) FROM candidate c LEFT JOIN zones z ON z.location_id = c.pickup_zone_id
                       WHERE z.location_id IS NULL OR c.borough IS DISTINCT FROM z.borough OR c.zone IS DISTINCT FROM z.zone""",
                    "zone ids and labels match the lookup")
        checks.append(CheckResult("zone_integrity", "referential", r.scalar() == 0, 0, r.scalar(), evidence=[r.call_id]))

        # 6. payment labels from the contract
        values = ", ".join(f"({k}, '{v.replace(chr(39), chr(39) * 2)}')" for k, v in c.domains.payment_type.items())
        r = self._q(f"""SELECT count(*) FROM candidate c LEFT JOIN (VALUES {values}) l(code, label) ON l.code = c.payment_type
                        WHERE l.code IS NULL OR c.payment_type_label IS DISTINCT FROM l.label""",
                    "payment labels follow the contract")
        checks.append(CheckResult("payment_labels", "domain", r.scalar() == 0, 0, r.scalar(), evidence=[r.call_id]))

        # 7. sanity range on revenue per trip
        lo, hi = c.thresholds.revenue_per_trip_range
        rpt = float(out["revenue"] or 0) / max(int(out["trips"] or 0), 1)
        checks.append(CheckResult("revenue_per_trip_sanity", "plausibility", lo <= rpt <= hi, [lo, hi], round(rpt, 4),
                                  evidence=ev))

        reviewer_info: dict[str, Any] = {}
        if self.reviewer is not None and all(ch.passed for ch in checks):
            summary, ev_ids = self._review_summary(inp, checks)
            reply, call_id = self.reviewer(summary)
            reviewer_info = {"verdict": reply.verdict, "concerns": reply.concerns, "llm_call_id": call_id}
            checks.append(CheckResult("llm_review", "independent_review", reply.verdict == "ACCEPT",
                                      "ACCEPT", reply.verdict, "; ".join(reply.concerns)[:500], ev_ids + [call_id]))

        verdict = Verdict(all(ch.passed for ch in checks), checks, reviewer_info)
        for ch in checks:
            self.tracer.event("check", agent=self.name, name=ch.name, category=ch.category, passed=ch.passed,
                              expected=ch.expected, actual=ch.actual, detail=ch.detail, evidence=ch.evidence)
        return verdict

    def _review_summary(self, inp: VerifierInput, checks: list[CheckResult]) -> tuple[dict[str, Any], list[str]]:
        """Aggregates of the candidate for the reviewer, computed with the verifier's own SQL."""
        by_pt = self._q("SELECT payment_type, payment_type_label, sum(trips) AS trips, round(sum(revenue), 2) AS revenue, "
                        "round(sum(revenue) / nullif(sum(trips), 0), 2) AS revenue_per_trip "
                        "FROM candidate GROUP BY ALL ORDER BY 1", "review: totals by payment type")
        by_b = self._q("SELECT coalesce(borough, '(none)') AS borough, sum(trips) AS trips, round(sum(revenue), 2) AS revenue "
                       "FROM candidate GROUP BY 1 ORDER BY revenue DESC", "review: totals by borough")
        top = self._q("SELECT zone, borough, sum(trips) AS trips, round(sum(revenue), 2) AS revenue "
                      "FROM candidate GROUP BY ALL ORDER BY revenue DESC LIMIT 5", "review: top zones")
        return {
            "month": inp.month,
            "revenue_definition": inp.contract.revenue.definition,
            "caveats": inp.contract.revenue.caveats,
            "automated_checks": f"{sum(c.passed for c in checks)}/{len(checks)} passed",
            "by_payment_type": by_pt.as_records(),
            "by_borough": by_b.as_records(),
            "top_zones": top.as_records(),
        }, [by_pt.call_id, by_b.call_id, top.call_id]
