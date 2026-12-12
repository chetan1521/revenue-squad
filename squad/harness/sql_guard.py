"""SQL guard: decides whether an agent-written query may run.

Layers (all must pass):
 1. DuckDB's own parser: exactly one statement, of type SELECT (covers WITH/DESCRIBE/SUMMARIZE).
 2. Deny list of keywords and file-reading functions, checked outside string literals.
 3. Table ACL: every table the query references must be on the agent's allowlist.
The engine sandbox in the gateway (no external access, locked config) is the backstop.
"""

from __future__ import annotations

import re

import duckdb

from squad.errors import GuardrailViolation

_DENY_KEYWORDS = {
    "pragma", "attach", "detach", "install", "load", "copy", "export", "import",
    "insert", "update", "delete", "drop", "create", "alter", "set", "reset", "call", "checkpoint", "vacuum",
}
_DENY_FUNCTIONS = {
    "read_parquet", "parquet_scan", "read_csv", "read_csv_auto", "read_json", "read_json_auto",
    "read_ndjson", "read_text", "read_blob", "glob", "sniff_csv", "parquet_metadata", "parquet_schema",
    "duckdb_secrets", "duckdb_settings", "getenv", "query_table", "query",
}

_STRING_LITERAL = re.compile(r"'(?:[^']|'')*'")
_LINE_COMMENT = re.compile(r"--[^\n]*")
_BLOCK_COMMENT = re.compile(r"/\*.*?\*/", re.S)
_WORD = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")

_PARSER = duckdb.connect(":memory:")  # parser only; never executes anything


def _strip(sql: str) -> str:
    sql = _BLOCK_COMMENT.sub(" ", sql)
    sql = _LINE_COMMENT.sub(" ", sql)
    return _STRING_LITERAL.sub("''", sql)


def referenced_tables(sql: str) -> set[str]:
    """Tables a query reads, from DuckDB's parser. Must use a connection with no tables:
    on a connection where the views exist, get_table_names omits them (found in testing)."""
    return {t.lower() for t in _PARSER.get_table_names(sql, qualified=False)}


def check_sql(sql: str, allowed_tables: set[str]) -> None:
    """Raise GuardrailViolation if `sql` is not allowed for an agent with `allowed_tables`."""
    if not sql or not sql.strip():
        raise GuardrailViolation("empty SQL")

    try:
        statements = _PARSER.extract_statements(sql)
    except duckdb.Error as e:
        raise GuardrailViolation(f"SQL does not parse: {str(e)[:200]}") from e
    if len(statements) != 1:
        raise GuardrailViolation(f"exactly one statement allowed, got {len(statements)}")
    if statements[0].type != duckdb.StatementType.SELECT:
        raise GuardrailViolation(f"only SELECT-type statements allowed, got {statements[0].type.name}")

    words = {w.lower() for w in _WORD.findall(_strip(sql))}
    bad_kw = words & _DENY_KEYWORDS
    if bad_kw:
        raise GuardrailViolation(f"forbidden keyword(s): {sorted(bad_kw)}")
    bad_fn = words & _DENY_FUNCTIONS
    if bad_fn:
        raise GuardrailViolation(f"forbidden function(s): {sorted(bad_fn)}")

    try:
        tables = referenced_tables(sql)
    except duckdb.Error as e:  # fail closed: if we can't tell what it reads, it doesn't run
        raise GuardrailViolation(f"could not determine referenced tables: {str(e)[:200]}") from e
    extra = tables - {t.lower() for t in allowed_tables}
    if extra:
        raise GuardrailViolation(f"table(s) not allowed for this agent: {sorted(extra)}")
