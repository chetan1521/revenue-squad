"""M2: SQL guard and gateway guardrails (G1-G4) and trace capture."""

import pytest

from squad.errors import BudgetExceeded, GuardrailViolation
from squad.harness.sql_guard import check_sql

ALL = {"raw_trips", "zones", "trips", "candidate"}


@pytest.mark.parametrize("sql", [
    "SELECT 1",
    "WITH a AS (SELECT 1 AS x) SELECT x FROM a",
    "DESCRIBE raw_trips",
    "SUMMARIZE raw_trips",
    "SELECT 'drop table x' AS harmless_string",
    "-- comment\nSELECT 2",
])
def test_guard_allows_read_only(sql):
    check_sql(sql, ALL)


@pytest.mark.parametrize("sql,reason", [
    ("SELECT 1; DROP TABLE x", "exactly one"),
    ("CREATE TABLE z AS SELECT 1", "only SELECT"),
    ("COPY (SELECT 1) TO 'x.csv'", "only SELECT"),
    ("INSERT INTO t VALUES (1)", "only SELECT"),
    ("ATTACH 'evil.db'", "only SELECT"),
    ("SET threads=1", "only SELECT"),
    ("PRAGMA version", "forbidden keyword"),
    ("SELECT * FROM read_parquet('other.parquet')", "forbidden function"),
    ("SELECT * FROM read_csv_auto('x.csv')", "forbidden function"),
    ("SELECT getenv('AWS_SECRET_ACCESS_KEY')", "forbidden function"),
    ("", "empty"),
    ("SELEC broken", "does not parse"),
])
def test_guard_blocks(sql, reason):
    with pytest.raises(GuardrailViolation, match=reason):
        check_sql(sql, ALL)


def test_guard_table_acl():
    with pytest.raises(GuardrailViolation, match="not allowed"):
        check_sql("SELECT * FROM candidate", {"trips", "zones"})


# ---- gateway (live connection) -------------------------------------------

def test_gateway_profiler_can_read_raw(gateway):
    r = gateway.query("profiler", "SELECT count(*) AS n FROM raw_trips", "row count")
    assert r.scalar() == 4000
    assert r.call_id.startswith("c")


def test_gateway_builder_cannot_read_raw_trips(gateway):
    with pytest.raises(GuardrailViolation, match="not allowed"):
        gateway.query("builder", "SELECT count(*) FROM raw_trips", "sneak")


def test_gateway_verifier_cannot_see_candidate_until_registered_and_builder_never(gateway):
    import pandas as pd
    gateway.register_candidate(pd.DataFrame({"x": [1, 2]}))
    assert gateway.query("verifier", "SELECT sum(x) FROM candidate", "t").scalar() == 3
    with pytest.raises(GuardrailViolation):
        gateway.query("builder", "SELECT * FROM candidate", "peek at output")


def test_gateway_unknown_agent_has_no_access(gateway):
    with pytest.raises(GuardrailViolation, match="unknown agent"):
        gateway.query("reporter", "SELECT 1", "x")


def test_gateway_engine_sandbox_blocks_other_files_even_if_guard_bypassed(gateway, tmp_path):
    # simulate a guard bug: call the connection directly with a file read
    import duckdb
    other = (tmp_path / "other.parquet").as_posix()
    with pytest.raises(duckdb.Error):
        gateway.con.execute(f"SELECT * FROM read_parquet('{other}')").fetchall()
    with pytest.raises(duckdb.Error):
        gateway.con.execute("SET enable_external_access=true")


def test_gateway_caps_rows_to_agent(gateway):
    r = gateway.query("profiler", "SELECT * FROM raw_trips", "careless select star")
    assert r.row_count == 4000
    assert len(r.rows) == gateway.max_rows_to_agent
    assert r.truncated


def test_gateway_keep_full_returns_whole_result_to_harness(gateway):
    r = gateway.query("profiler", "SELECT PULocationID FROM raw_trips", "full", keep_full=True)
    assert len(r.full) == 4000 and len(r.rows) == gateway.max_rows_to_agent


def test_gateway_charges_sql_budget(gateway):
    gateway.budget.sql_lim = {**gateway.budget.sql_lim, "max_calls_per_agent": 2}
    gateway.query("profiler", "SELECT 1", "a")
    gateway.query("profiler", "SELECT 1", "b")
    with pytest.raises(BudgetExceeded):
        gateway.query("profiler", "SELECT 1", "c")


def test_gateway_records_every_call_and_block_in_trace(gateway):
    gateway.query("profiler", "SELECT 1 AS one", "trace me")
    with pytest.raises(GuardrailViolation):
        gateway.query("profiler", "DROP TABLE zones", "bad")
    ev = gateway.tracer.events()
    sql_ev = [e for e in ev if e["type"] == "tool.sql"]
    guard_ev = [e for e in ev if e["type"] == "guardrail"]
    assert sql_ev and sql_ev[-1]["purpose"] == "trace me" and sql_ev[-1]["result_preview"] == [[1]]
    assert guard_ev and "DROP" in guard_ev[-1]["sql"]
