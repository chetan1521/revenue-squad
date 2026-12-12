"""Mapping DuckDB physical types to the contract's type families."""

from __future__ import annotations

_INTEGER = {"TINYINT", "SMALLINT", "INTEGER", "BIGINT", "HUGEINT", "UTINYINT", "USMALLINT", "UINTEGER", "UBIGINT"}
_FLOAT = {"FLOAT", "DOUBLE", "REAL"}

# the type each logical column has in the normalised `trips` view
FAMILY_TARGET = {"timestamp": "TIMESTAMP", "integer": "INTEGER", "numeric": "DOUBLE", "text": "VARCHAR"}


def family_of(duck_type: str) -> str:
    t = duck_type.upper()
    if t in _INTEGER:
        return "integer"
    if t in _FLOAT or t.startswith("DECIMAL"):
        return "numeric"
    if t.startswith("TIMESTAMP") or t == "DATE":
        return "timestamp"
    if t in ("VARCHAR", "TEXT") or t.startswith("VARCHAR"):
        return "text"
    return "other"


def family_compatible(actual: str, required: str) -> bool:
    """An integer column satisfies a numeric requirement; nothing else is implicit."""
    return actual == required or (required == "numeric" and actual == "integer")


def is_numeric_family(family: str) -> bool:
    return family in ("integer", "numeric")
