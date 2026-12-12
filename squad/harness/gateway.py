"""SQL gateway: the only path from an agent to data.

- One in-memory DuckDB connection, sandboxed: external access disabled except the two
  source files, configuration locked.
- Views are created by the harness, never by agents:
    raw_trips  source file as-is (profiler)
    zones      zone lookup (all agents)
    trips      source normalised to contract column names via the approved column map
    candidate  the builder's output, registered for the verifier only
- Every agent query passes the SQL guard, is charged to the budget, has a timeout,
  has its result capped before it can reach a model, and is recorded in the trace.
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd

from squad.errors import GuardrailViolation, SquadError
from squad.harness.budget import BudgetGovernor
from squad.harness.sql_guard import check_sql
from squad.harness.trace import Tracer, sha256_text

AGENT_TABLES: dict[str, set[str]] = {
    "profiler": {"raw_trips", "zones"},
    "builder": {"trips", "zones"},
    "verifier": {"trips", "zones", "candidate"},
}


@dataclass
class QueryResult:
    call_id: str
    columns: list[str]
    rows: list[tuple]
    row_count: int
    truncated: bool
    duration_ms: int
    full: pd.DataFrame | None = field(default=None, repr=False)

    def as_records(self) -> list[dict[str, Any]]:
        return [dict(zip(self.columns, r)) for r in self.rows]

    def scalar(self) -> Any:
        return self.rows[0][0] if self.rows else None


def _posix(p: Path) -> str:
    return str(p.resolve()).replace("\\", "/")


class SqlGateway:
    def __init__(self, source_path: Path, zones_path: Path, tracer: Tracer, budget: BudgetGovernor,
                 sql_limits: dict[str, Any]):
        self.source_path = source_path
        self.zones_path = zones_path
        self.tracer = tracer
        self.budget = budget
        self.timeout_s = sql_limits["query_timeout_seconds"]
        self.max_rows_to_agent = sql_limits["max_rows_to_agent"]
        self.con = duckdb.connect(":memory:")
        src, zones = _posix(source_path), _posix(zones_path)
        self._admin(f"CREATE VIEW raw_trips AS SELECT * FROM read_parquet('{src}')")
        self._admin(
            f"CREATE VIEW zones AS SELECT LocationID::INTEGER AS location_id, Borough AS borough, "
            f"Zone AS zone, service_zone FROM read_csv_auto('{zones}')"
        )
        # sandbox: from here on only the two source files are reachable and config can't change
        self._admin(f"SET allowed_paths=['{src}', '{zones}']")
        self._admin("SET enable_external_access=false")
        self._admin("SET lock_configuration=true")

    # ---- harness-only operations (never exposed to agents) --------------
    def _admin(self, sql: str) -> None:
        self.con.execute(sql)

    def create_trips_view(self, select_list: list[str]) -> None:
        """Called by the harness after the drift decision. `select_list` items are
        '<physical expression> AS <logical name>' built by the policy from validated mappings."""
        self._admin("CREATE OR REPLACE VIEW trips AS SELECT " + ", ".join(select_list) + " FROM raw_trips")
        self.tracer.event("gateway.view", view="trips", select_list=select_list)

    def register_candidate(self, df: pd.DataFrame) -> None:
        self.con.register("candidate_df", df)
        self._admin("CREATE OR REPLACE VIEW candidate AS SELECT * FROM candidate_df")
        self.tracer.event("gateway.view", view="candidate", rows=len(df))

    def source_columns(self) -> list[tuple[str, str]]:
        return [(r[0], r[1]) for r in self.con.execute("DESCRIBE raw_trips").fetchall()]

    # ---- the agent-facing tool -------------------------------------------
    def query(self, agent: str, sql: str, purpose: str, keep_full: bool = False) -> QueryResult:
        """Run an agent's SQL. `keep_full=True` returns the whole result to the harness
        (used for the builder's output table); what a model sees is always capped."""
        call_id = self.tracer.next_id("c")
        allowed = AGENT_TABLES.get(agent)
        if allowed is None:
            raise GuardrailViolation(f"unknown agent '{agent}' has no SQL access")
        try:
            check_sql(sql, allowed)
        except GuardrailViolation as e:
            self.tracer.event("guardrail", guardrail="G1_sql_guard", call_id=call_id, agent=agent,
                              sql=sql, purpose=purpose, blocked=str(e))
            raise
        self.budget.charge_sql(agent)

        timer = threading.Timer(self.timeout_s, self.con.interrupt)
        start = time.time()
        timer.start()
        try:
            rel = self.con.execute(sql)
            df = rel.df()
        except duckdb.Error as e:
            self.tracer.event("tool.sql", call_id=call_id, agent=agent, purpose=purpose, sql=sql,
                              status="error", error=str(e)[:500], duration_ms=int((time.time() - start) * 1000))
            raise SquadError(f"SQL error in {call_id}: {str(e)[:300]}") from e
        finally:
            timer.cancel()

        duration = int((time.time() - start) * 1000)
        n = len(df)
        capped = df.head(self.max_rows_to_agent)
        rows = [tuple(_py(v) for v in r) for r in capped.itertuples(index=False, name=None)]
        result_blob = self.tracer.blob({"columns": list(df.columns), "rows": rows}) if n <= 2000 else None
        self.tracer.event(
            "tool.sql", call_id=call_id, agent=agent, purpose=purpose, sql=sql, status="ok",
            rows_returned=n, truncated=n > self.max_rows_to_agent, duration_ms=duration,
            result_preview=rows[:5], result_ref=result_blob,
            result_hash=sha256_text(df.to_csv(index=False)),
        )
        return QueryResult(call_id, list(df.columns), rows, n, n > self.max_rows_to_agent, duration,
                           full=df if keep_full else None)

    def close(self) -> None:
        self.con.close()


def _py(v: Any) -> Any:
    """Convert numpy/pandas scalars to plain Python for JSON and model context."""
    if v is None:
        return None
    if hasattr(v, "item"):
        try:
            return v.item()
        except (ValueError, AttributeError):
            pass
    if isinstance(v, float) and v != v:  # NaN
        return None
    if isinstance(v, pd.Timestamp):
        return v.isoformat()
    return v
