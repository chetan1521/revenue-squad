"""Typed objects passed between profiler, policy and orchestrator."""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class ColumnProfile(BaseModel):
    name: str
    type: str
    family: str
    null_rate: float
    mean: float | None = None
    min: float | None = None
    max: float | None = None


class SourceProfile(BaseModel):
    month: str
    row_count: int
    columns: dict[str, ColumnProfile]
    payment_type_counts: dict[str, int] = Field(default_factory=dict)  # keys are raw values as text
    vendor_ids: list[int] = Field(default_factory=list)
    out_of_month_rows: int | None = None
    duplicate_rows: int | None = None
    evidence: dict[str, str] = Field(default_factory=dict)  # fact -> SQL call_id


class BaselineColumn(BaseModel):
    family: str
    null_rate_max: float
    mean_min: float | None = None
    mean_max: float | None = None

    @property
    def mean_mid(self) -> float | None:
        if self.mean_min is None or self.mean_max is None:
            return None
        return (self.mean_min + self.mean_max) / 2


class Baseline(BaseModel):
    reference_months: list[str]
    row_count_mean: float
    columns: dict[str, BaselineColumn]
    payment_types_seen: list[int]
    vendor_ids_seen: list[int]


class Action(str, Enum):
    INFO = "INFO"            # expected variation, nothing to do
    ADAPT = "ADAPT"          # handled by an explicit, logged adaptation
    WARN = "WARN"            # proceed, flagged in the report
    STOP = "STOP"            # refuse
    NEEDS_REVIEW = "NEEDS_REVIEW"  # rules can't settle it; model proposal + gates decide


SEVERITY = {Action.INFO: 0, Action.ADAPT: 1, Action.WARN: 2, Action.NEEDS_REVIEW: 3, Action.STOP: 4}


class Finding(BaseModel):
    id: str
    kind: str        # schema_missing | schema_case | schema_new | type_change | domain | stats | volume | temporal | duplicates
    column: str | None = None
    detail: str
    observed: Any = None
    expected: Any = None
    rule_action: Action
    candidates: list[str] = Field(default_factory=list)  # rename candidates for NEEDS_REVIEW
    evidence: list[str] = Field(default_factory=list)


class Proposal(BaseModel):
    """What the drift analyst model may propose for one finding."""
    finding_id: str
    action: Action
    mapping_to: str | None = None   # for a missing required column: the physical column to use
    rationale: str = ""


class FindingDecision(BaseModel):
    finding_id: str
    rule_action: Action
    proposed_action: Action | None = None
    final_action: Action
    overridden: bool = False
    gates: list[dict[str, Any]] = Field(default_factory=list)
    reason: str


class DriftDecision(BaseModel):
    proceed: bool
    decisions: list[FindingDecision]
    column_map: dict[str, str]          # logical column -> physical column
    casts: dict[str, str]               # logical column -> target DuckDB type, when a cast is needed
    stop_reasons: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    adaptations: list[str] = Field(default_factory=list)
