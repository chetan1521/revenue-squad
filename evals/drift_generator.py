"""Write drifted copies of a real month, one file per scenario.

Usage: python -m evals.drift_generator --base data/raw/yellow_tripdata_2024-01.parquet [--only D3,D5]
"""

from __future__ import annotations

import argparse
from pathlib import Path

import duckdb

from evals.scenarios import SCENARIOS
from squad.config import SCENARIO_DIR


def generate(base: Path, scenario_id: str, out_dir: Path = SCENARIO_DIR) -> Path:
    s = SCENARIOS[scenario_id]
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"{base.stem}__{scenario_id}.parquet"
    if out.exists() and out.stat().st_mtime >= base.stat().st_mtime:
        return out
    con = duckdb.connect()
    try:
        con.execute(f"CREATE VIEW src AS SELECT * FROM read_parquet('{base.resolve().as_posix()}')")
        tmp = out.with_suffix(".tmp")
        con.execute(f"COPY ({s.select_sql}) TO '{tmp.as_posix()}' (FORMAT parquet)")
    finally:
        con.close()
    tmp.replace(out)
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", type=Path, required=True)
    ap.add_argument("--only", default="")
    a = ap.parse_args()
    ids = a.only.split(",") if a.only else list(SCENARIOS)
    for sid in ids:
        print(sid, generate(a.base, sid))


if __name__ == "__main__":
    main()
