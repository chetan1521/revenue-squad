"""Profiling queries. All run as the 'profiler' agent through the SQL gateway, so every
fact in a profile is backed by a recorded query (its call_id is kept as evidence)."""

from __future__ import annotations

from typing import Any

from squad.drift.models import ColumnProfile, SourceProfile
from squad.drift.types import family_of
from squad.harness.gateway import SqlGateway

AGENT = "profiler"


def q(name: str) -> str:
    """Quote an identifier (physical column names come from the source and are untrusted)."""
    return '"' + name.replace('"', '""') + '"'


def describe(gw: SqlGateway) -> tuple[list[tuple[str, str]], str]:
    r = gw.query(AGENT, "DESCRIBE raw_trips", "read source schema")
    return [(row[0], row[1]) for row in r.rows], r.call_id


def column_stats(gw: SqlGateway, month: str) -> SourceProfile:
    """Schema + per-column null rate and numeric stats, in one pass over the file."""
    cols, describe_id = describe(gw)
    parts = ["count(*) AS n"]
    for i, (name, _t) in enumerate(cols):
        c = q(name)
        parts.append(f"count({c}) AS nn_{i}")
        parts.append(f"avg(TRY_CAST({c} AS DOUBLE)) AS avg_{i}")
        parts.append(f"min(TRY_CAST({c} AS DOUBLE)) AS min_{i}")
        parts.append(f"max(TRY_CAST({c} AS DOUBLE)) AS max_{i}")
    r = gw.query(AGENT, "SELECT " + ", ".join(parts) + " FROM raw_trips", "row count and per-column stats")
    rec = r.as_records()[0]
    n = int(rec["n"])
    profiles: dict[str, ColumnProfile] = {}
    for i, (name, t) in enumerate(cols):
        nn = int(rec[f"nn_{i}"])
        profiles[name] = ColumnProfile(
            name=name, type=t, family=family_of(t),
            null_rate=0.0 if n == 0 else round(1 - nn / n, 6),
            mean=_f(rec[f"avg_{i}"]), min=_f(rec[f"min_{i}"]), max=_f(rec[f"max_{i}"]),
        )
    return SourceProfile(month=month, row_count=n, columns=profiles,
                         evidence={"schema": describe_id, "column_stats": r.call_id})


def semantic_stats(gw: SqlGateway, phys: dict[str, str], casts: dict[str, str], month: str) -> dict[str, Any]:
    """Checks that need the resolved column map: payment domain, vendors, month boundary,
    duplicates, and revenue component means after any approved cast."""

    def expr(logical: str) -> str:
        e = q(phys[logical])
        return f"TRY_CAST({e} AS {casts[logical]})" if logical in casts else e

    out: dict[str, Any] = {"evidence": {}}
    if "payment_type" in phys:
        r = gw.query(AGENT, f"SELECT CAST({q(phys['payment_type'])} AS VARCHAR) AS v, count(*) AS n "
                            f"FROM raw_trips GROUP BY 1 ORDER BY 1", "payment_type domain")
        out["payment_type_counts"] = {str(v): int(n) for v, n in r.rows}
        out["evidence"]["payment_type_domain"] = r.call_id
    if "VendorID" in phys:
        r = gw.query(AGENT, f"SELECT DISTINCT TRY_CAST({q(phys['VendorID'])} AS INTEGER) FROM raw_trips ORDER BY 1",
                     "vendor domain")
        out["vendor_ids"] = [int(v[0]) for v in r.rows if v[0] is not None]
        out["evidence"]["vendor_domain"] = r.call_id
    if "tpep_pickup_datetime" in phys:
        p = expr("tpep_pickup_datetime")
        r = gw.query(AGENT, f"SELECT count(*) FILTER (WHERE date_trunc('month', {p}) <> DATE '{month}-01' "
                            f"OR {p} IS NULL) AS out_of_month FROM raw_trips", "rows outside target month")
        out["out_of_month_rows"] = int(r.scalar())
        out["evidence"]["out_of_month"] = r.call_id
    r = gw.query(AGENT, "SELECT (SELECT count(*) FROM raw_trips) - (SELECT count(*) FROM "
                        "(SELECT DISTINCT * FROM raw_trips)) AS dup", "fully duplicated rows")
    out["duplicate_rows"] = int(r.scalar())
    out["evidence"]["duplicates"] = r.call_id

    means = []
    for logical in ("fare_amount", "tip_amount", "total_amount"):
        if logical in phys:
            e = expr(logical)
            means.append(f"avg(TRY_CAST({e} AS DOUBLE)) AS mean_{logical}, "
                         f"count(*) FILTER (WHERE {e} IS NULL) AS nulls_{logical}")
    if means:
        r = gw.query(AGENT, "SELECT " + ", ".join(means) + " FROM raw_trips", "revenue component means after mapping")
        out["component_stats"] = r.as_records()[0]
        out["evidence"]["component_stats"] = r.call_id
    return out


def cast_failures(gw: SqlGateway, physical: str, target_type: str) -> tuple[int, str]:
    """How many non-null values would be lost by casting `physical` to `target_type`."""
    c = q(physical)
    r = gw.query(AGENT, f"SELECT count(*) FROM raw_trips WHERE {c} IS NOT NULL AND TRY_CAST({c} AS {target_type}) IS NULL",
                 f"lossless cast check {physical} -> {target_type}")
    return int(r.scalar()), r.call_id


def _f(v: Any) -> float | None:
    return None if v is None else round(float(v), 6)
