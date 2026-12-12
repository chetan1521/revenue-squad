"""Builder agent: owns producing the number.

Gets the contract, the target month and (on retry) the verifier's sanitised feedback.
A SQL writer (a model in production; the reference template in tests) writes one query over
the normalised `trips` view and `zones`; the harness runs it through the gateway.
The builder never sees raw_trips, the verifier's queries or the verifier's numbers.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

import pandas as pd
from pydantic import BaseModel

from squad.contract import Contract
from squad.harness.gateway import SqlGateway
from squad.harness.trace import Tracer


class BuilderInput(BaseModel):
    """Everything the builder may know. There is deliberately no field for verifier internals."""
    month: str
    attempt: int
    contract_summary: str
    payment_labels: dict[int, str]
    feedback: list[str] = []          # sanitised: check names + categories + fixed hints
    previous_sql: str | None = None   # the builder's own last attempt, so it can fix it


@dataclass
class BuildResult:
    sql: str
    output: pd.DataFrame
    call_id: str
    writer_notes: dict = field(default_factory=dict)


SqlWriter = Callable[[BuilderInput], tuple[str, dict]]  # -> (sql, notes such as model call id)


def contract_summary(c: Contract) -> str:
    cols = ", ".join(f"{k} ({v})" for k, v in c.output.columns.items())
    return (
        f"Revenue definition: {c.revenue.definition}. Components: {c.revenue.components}.\n"
        f"Not revenue: {list(c.revenue.reported_not_revenue)} and pass-through {c.revenue.excluded_pass_through}.\n"
        f"Scope: {c.scope['month_rule']}; negative amounts are kept; unknown zones (264, 265) are kept.\n"
        f"Output grain: one row per {c.output.grain}.\n"
        f"Output columns, in this order: {cols}.\n"
        "gross_billed = sum(total_amount). negative_amount_trips = trips with fare_amount < 0 or tip_amount < 0.\n"
        "Available relations: trips(tpep_pickup_datetime TIMESTAMP, PULocationID INTEGER, payment_type INTEGER, "
        "fare_amount DOUBLE, tip_amount DOUBLE, total_amount DOUBLE, VendorID INTEGER) and "
        "zones(location_id INTEGER, borough VARCHAR, zone VARCHAR, service_zone VARCHAR)."
    )


def reference_sql(inp: BuilderInput) -> str:
    """The correct query. Used by the mock model and as the specification in tests."""
    labels = " ".join(f"WHEN {k} THEN '{v.replace(chr(39), chr(39) * 2)}'" for k, v in sorted(inp.payment_labels.items()))
    m = inp.month
    return f"""WITH t AS (
  SELECT * FROM trips
  WHERE tpep_pickup_datetime >= TIMESTAMP '{m}-01'
    AND tpep_pickup_datetime < TIMESTAMP '{m}-01' + INTERVAL 1 MONTH
)
SELECT
  t.PULocationID AS pickup_zone_id,
  z.borough,
  z.zone,
  t.payment_type,
  CASE t.payment_type {labels} END AS payment_type_label,
  count(*) AS trips,
  sum(t.fare_amount) AS fare_revenue,
  sum(t.tip_amount) AS tip_revenue,
  sum(t.fare_amount + t.tip_amount) AS revenue,
  sum(t.total_amount) AS gross_billed,
  count(*) FILTER (WHERE t.fare_amount < 0 OR t.tip_amount < 0) AS negative_amount_trips
FROM t
LEFT JOIN zones z ON z.location_id = t.PULocationID
GROUP BY ALL
ORDER BY pickup_zone_id, payment_type"""


def reference_writer(inp: BuilderInput) -> tuple[str, dict]:
    return reference_sql(inp), {"writer": "reference_template"}


class BuilderAgent:
    name = "builder"

    def __init__(self, gw: SqlGateway, tracer: Tracer, writer: SqlWriter):
        self.gw = gw
        self.tracer = tracer
        self.writer = writer

    def run(self, inp: BuilderInput) -> BuildResult:
        self.tracer.event("context.manifest", agent=self.name, attempt=inp.attempt,
                          inputs=sorted(BuilderInput.model_fields),
                          feedback=inp.feedback,
                          excluded_by_policy=["raw_trips", "verifier_sql", "verifier_expected_values",
                                              "verifier_control_totals", "profiler_reasoning"])
        sql, notes = self.writer(inp)
        try:
            r = self.gw.query(self.name, sql, f"build revenue summary (attempt {inp.attempt})", keep_full=True)
        except Exception as e:
            e.sql = sql  # so the repair loop can show the builder its own failing query
            raise
        return BuildResult(sql=sql, output=r.full, call_id=r.call_id, writer_notes=notes)
