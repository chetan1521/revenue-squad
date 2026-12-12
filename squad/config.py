"""Paths and configuration loading."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parent.parent
CONFIG_DIR = ROOT / "config"
DATA_DIR = ROOT / "data" / "raw"
SCENARIO_DIR = ROOT / "data" / "scenarios"
BASELINE_PATH = ROOT / "baselines" / "baseline.json"
RUNS_DIR = ROOT / "runs"
STATE_DB = ROOT / "state" / "state.db"
OUTPUTS_DIR = ROOT / "outputs"
REFUSALS_DIR = ROOT / "refusals"
SPEND_DIR = ROOT / ".spend"

TRIP_URL = "https://d37ci6vzurychx.cloudfront.net/trip-data/yellow_tripdata_{month}.parquet"
ZONE_URL = "https://d37ci6vzurychx.cloudfront.net/misc/taxi_zone_lookup.csv"


def load_yaml(path: Path) -> dict[str, Any]:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


@dataclass(frozen=True)
class Limits:
    raw: dict[str, Any]

    @property
    def run(self) -> dict[str, Any]:
        return self.raw["run"]

    @property
    def sql(self) -> dict[str, Any]:
        return self.raw["sql"]

    @property
    def llm(self) -> dict[str, Any]:
        return self.raw["llm"]

    @property
    def spend(self) -> dict[str, Any]:
        return self.raw["spend"]


def load_limits(path: Path | None = None) -> Limits:
    return Limits(load_yaml(path or CONFIG_DIR / "limits.yaml"))


def load_model_prices(path: Path | None = None) -> dict[str, dict[str, Any]]:
    return load_yaml(path or CONFIG_DIR / "models.yaml")["models"]


def load_env_file(path: Path | None = None) -> None:
    """Load KEY=VALUE pairs from the repo's .env into the process environment.

    Existing environment variables win. Values are never logged.
    """
    path = path or ROOT / ".env"
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))
