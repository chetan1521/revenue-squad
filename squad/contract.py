"""Typed view of config/contract.yaml."""

from __future__ import annotations

from pathlib import Path

from pydantic import BaseModel

from squad.config import CONFIG_DIR, load_yaml


class Thresholds(BaseModel):
    out_of_month_share_max: float
    required_null_rate_max: float
    duplicate_share_max: float
    row_count_ratio_range: tuple[float, float]
    component_mean_ratio_range: tuple[float, float]
    rename_stats_ratio_range: tuple[float, float]
    rename_null_rate_abs_tol: float
    reconcile_abs_tol: float
    revenue_per_trip_range: tuple[float, float]


class Revenue(BaseModel):
    definition: str
    components: list[str]
    reported_not_revenue: dict[str, str]
    excluded_pass_through: list[str]
    caveats: list[str]


class Columns(BaseModel):
    required: dict[str, str]  # logical name -> type family
    known_optional: list[str]


class Domains(BaseModel):
    payment_type: dict[int, str]
    VendorID_known: list[int]
    pickup_zone_id_range: tuple[int, int]


class Output(BaseModel):
    grain: list[str]
    columns: dict[str, str]


class Contract(BaseModel):
    version: int
    dataset: str
    revenue: Revenue
    columns: Columns
    domains: Domains
    output: Output
    scope: dict[str, str]
    thresholds: Thresholds

    @property
    def known_columns(self) -> set[str]:
        return set(self.columns.required) | set(self.columns.known_optional)


CONTRACT_PATH = CONFIG_DIR / "contract.yaml"


def load_contract(path: Path | None = None) -> Contract:
    return Contract.model_validate(load_yaml(path or CONTRACT_PATH))
