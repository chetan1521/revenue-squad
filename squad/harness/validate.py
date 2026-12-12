"""Output validation done by the harness before the verifier sees anything."""

from __future__ import annotations

import pandas as pd

from squad.contract import Contract

_KIND = {"integer": "iu", "numeric": "iuf", "text": "OSU"}


def output_schema_errors(df: pd.DataFrame | None, contract: Contract) -> list[str]:
    if df is None:
        return ["no output produced"]
    errors = []
    want = list(contract.output.columns)
    got = list(df.columns)
    missing = [c for c in want if c not in got]
    extra = [c for c in got if c not in want]
    if missing:
        errors.append(f"missing columns: {missing}")
    if extra:
        errors.append(f"unexpected columns: {extra}")
    for col, fam in contract.output.columns.items():
        if col in df.columns and len(df):
            s = df[col]
            kind = s.dtype.kind
            if fam == "integer" and kind == "f":
                # DuckDB SUM() over integers returns HUGEINT, which pandas loads as float64.
                # Accept it when every value is a whole number (found in the first live run).
                vals = s.dropna()
                if not (vals == vals.round()).all():
                    errors.append(f"column {col} has non-integer values, expected integer")
                continue
            if fam in ("integer", "numeric") and kind not in _KIND[fam]:
                errors.append(f"column {col} has type {s.dtype}, expected {fam}")
    if len(df) == 0:
        errors.append("output has no rows")
    return errors
