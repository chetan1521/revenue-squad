"""Deliberately wrong builders. The verifier must reject every one.

Each mutation is a plausible mistake a model (or a person) could make writing the query.
They are applied as text edits to the correct reference query, and every edit is asserted to
apply, so a mutation can't silently become a no-op."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from squad.agents.builder import BuilderInput, reference_sql


@dataclass(frozen=True)
class Mutation:
    id: str
    title: str
    apply: Callable[[str], str]
    should_fail: tuple[str, ...]  # at least one of these checks must fail


def _sub(old: str, new: str) -> Callable[[str], str]:
    def f(sql: str) -> str:
        assert old in sql, f"mutation anchor not found: {old!r}"
        return sql.replace(old, new)
    return f


MUTATIONS: dict[str, Mutation] = {m.id: m for m in [
    Mutation("M1", "Forgets tips in revenue",
             _sub("sum(t.fare_amount + t.tip_amount) AS revenue", "sum(t.fare_amount) AS revenue"),
             ("revenue_total", "revenue_row_identity")),
    Mutation("M2", "Uses total_amount (with pass-through fees) as revenue",
             _sub("sum(t.fare_amount + t.tip_amount) AS revenue", "sum(t.total_amount) AS revenue"),
             ("revenue_total",)),
    Mutation("M3", "Join fans out: duplicate zone rows",
             _sub("LEFT JOIN zones z ON z.location_id = t.PULocationID",
                  "LEFT JOIN (SELECT * FROM zones UNION ALL SELECT * FROM zones WHERE location_id < 50) z "
                  "ON z.location_id = t.PULocationID"),
             ("trip_count_conservation", "per_zone_trips")),
    Mutation("M4", "Swaps payment codes 1 and 2",
             _sub("  t.payment_type,\n",
                  "  CASE t.payment_type WHEN 1 THEN 2 WHEN 2 THEN 1 ELSE t.payment_type END AS payment_type,\n"),
             ("per_payment_type", "payment_labels")),
    Mutation("M5", "No month filter (includes out-of-month rows)",
             _sub("WHERE tpep_pickup_datetime >= TIMESTAMP", "WHERE TRUE OR tpep_pickup_datetime >= TIMESTAMP"),
             ("trip_count_conservation",)),
    Mutation("M6", "Revenue in cents",
             _sub("sum(t.fare_amount + t.tip_amount) AS revenue", "sum(t.fare_amount + t.tip_amount) * 100 AS revenue"),
             ("revenue_total", "revenue_per_trip_sanity")),
    Mutation("M7", "Drops unknown zones 264/265",
             _sub("FROM t\nLEFT JOIN", "FROM (SELECT * FROM t WHERE PULocationID < 264) t\nLEFT JOIN"),
             ("trip_count_conservation", "per_zone_trips")),
    Mutation("M8", "Wrong grain: also groups by vendor",
             _sub("GROUP BY ALL", "GROUP BY t.PULocationID, z.borough, z.zone, t.payment_type, t.VendorID"),
             ("grain_unique",)),
    Mutation("M9", "Rounds each fare to whole dollars before summing",
             _sub("sum(t.fare_amount + t.tip_amount) AS revenue", "sum(round(t.fare_amount) + t.tip_amount) AS revenue"),
             ("revenue_total", "revenue_row_identity")),
    Mutation("M10", "Negative fares dropped silently",
             _sub("WHERE tpep_pickup_datetime >= TIMESTAMP", "WHERE fare_amount >= 0 AND tpep_pickup_datetime >= TIMESTAMP"),
             ("trip_count_conservation",)),
]}


def mutated_writer(mutation_id: str):
    m = MUTATIONS[mutation_id]

    def writer(inp: BuilderInput) -> tuple[str, dict]:
        return m.apply(reference_sql(inp)), {"writer": f"mutation:{mutation_id}"}
    return writer
