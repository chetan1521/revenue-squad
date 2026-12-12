"""Shared fixtures: a small synthetic month in the real 2025 schema."""

from __future__ import annotations

from pathlib import Path

import duckdb
import pytest

from squad.config import load_limits
from squad.harness.budget import BudgetGovernor
from squad.harness.gateway import SqlGateway
from squad.harness.trace import Tracer

N_ROWS = 4000


def make_month(path: Path, month: str = "2025-01", n: int = N_ROWS, with_cbd: bool = True) -> Path:
    """Write a deterministic synthetic yellow-taxi parquet for `month`."""
    con = duckdb.connect()
    cbd = ", CASE WHEN i % 3 = 0 THEN 0.75 ELSE 0.0 END::DOUBLE AS cbd_congestion_fee" if with_cbd else ""
    con.execute(f"""
        COPY (
          SELECT
            (1 + i % 2)::INTEGER AS VendorID,
            -- ~0.2% of rows fall in the previous month, like real files (below the 1% STOP threshold)
            TIMESTAMP '{month}-01 00:00:00' + INTERVAL (i * 600) SECOND
              - CASE WHEN i % 500 = 7 THEN INTERVAL 1 MONTH ELSE INTERVAL 0 SECOND END AS tpep_pickup_datetime,
            TIMESTAMP '{month}-01 00:15:00' + INTERVAL (i * 600) SECOND AS tpep_dropoff_datetime,
            (1 + i % 3)::BIGINT AS passenger_count,
            (1.0 + (i % 10))::DOUBLE AS trip_distance,
            1::BIGINT AS RatecodeID,
            'N' AS store_and_fwd_flag,
            (1 + i % 265)::INTEGER AS PULocationID,
            (1 + (i * 7) % 265)::INTEGER AS DOLocationID,
            (i % 5)::BIGINT AS payment_type,
            -- fractional cents and ~1% negative adjustments, like real files
            CASE WHEN i % 97 = 3 THEN -5.5 ELSE 10.0 + (i % 20) + 0.37 * (i % 3) END::DOUBLE AS fare_amount,
            1.0::DOUBLE AS extra,
            0.5::DOUBLE AS mta_tax,
            CASE WHEN i % 5 = 1 THEN 3.0 ELSE 0.0 END::DOUBLE AS tip_amount,
            0.0::DOUBLE AS tolls_amount,
            1.0::DOUBLE AS improvement_surcharge,
            (CASE WHEN i % 97 = 3 THEN -5.5 ELSE 10.0 + (i % 20) + 0.37 * (i % 3) END)
              + 2.5 + CASE WHEN i % 5 = 1 THEN 3.0 ELSE 0.0 END::DOUBLE AS total_amount,
            0.0::DOUBLE AS congestion_surcharge,
            0.0::DOUBLE AS Airport_fee
            {cbd}
          FROM range({n}) t(i)
        ) TO '{path.as_posix()}' (FORMAT parquet)
    """)
    con.close()
    return path


def make_zones(path: Path) -> Path:
    lines = ['"LocationID","Borough","Zone","service_zone"']
    for i in range(1, 266):
        lines.append(f'{i},"Borough{i % 5}","Zone {i}","Yellow Zone"')
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


@pytest.fixture
def small_month(tmp_path) -> Path:
    return make_month(tmp_path / "yellow_tripdata_2025-01.parquet")


@pytest.fixture
def zones_csv(tmp_path) -> Path:
    return make_zones(tmp_path / "taxi_zone_lookup.csv")


@pytest.fixture
def tracer(tmp_path) -> Tracer:
    return Tracer(tmp_path / "run", "test-run")


@pytest.fixture
def budget() -> BudgetGovernor:
    lim = load_limits()
    return BudgetGovernor(lim.run, lim.sql, lim.spend["per_run_cap_usd"])


@pytest.fixture
def gateway(small_month, zones_csv, tracer, budget) -> SqlGateway:
    gw = SqlGateway(small_month, zones_csv, tracer, budget, load_limits().sql)
    yield gw
    gw.close()
