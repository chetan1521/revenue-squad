"""Per-process resources for one run: tracer, budget, ledger, SQL gateway, model client.

Resources live outside the LangGraph state (state holds only small, serialisable facts),
so after a resume they are rebuilt from the state: the gateway re-creates the `trips` view
from the persisted drift decision, the budget restores its persisted counters.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from squad.config import OUTPUTS_DIR, REFUSALS_DIR, RUNS_DIR, SPEND_DIR, Limits, load_model_prices
from squad.contract import Contract
from squad.drift.models import Baseline, DriftDecision
from squad.harness import policy
from squad.harness.budget import BudgetGovernor
from squad.harness.gateway import SqlGateway
from squad.harness.ledger import Price, SpendLedger
from squad.harness.trace import Tracer
from squad.llm.client import LLMClient
from squad.llm.providers import BedrockProvider, MockProvider
from squad.llm.roles import MOCK_RESPONDERS


@dataclass
class Runtime:
    run_id: str
    model_id: str
    contract: Contract
    baseline: Baseline
    limits: Limits
    runs_dir: Path = RUNS_DIR
    outputs_dir: Path = OUTPUTS_DIR
    refusals_dir: Path = REFUSALS_DIR
    ledger_path: Path = SPEND_DIR / "ledger.jsonl"
    provider_override: Any = None
    _gw: SqlGateway | None = field(default=None, init=False)
    _llm: LLMClient | None = field(default=None, init=False)

    def __post_init__(self) -> None:
        self.run_dir = self.runs_dir / self.run_id
        self.run_dir.mkdir(parents=True, exist_ok=True)
        self.tracer = Tracer(self.run_dir, self.run_id)
        self.budget = BudgetGovernor(self.limits.run, self.limits.sql, self.limits.spend["per_run_cap_usd"])
        self.ledger = SpendLedger(self.ledger_path, self.limits.spend["hard_cap_usd"], self.limits.spend["working_cap_usd"])

    # ---- gateway ---------------------------------------------------------
    def gateway(self, state: dict[str, Any]) -> SqlGateway:
        if self._gw is None:
            self._gw = SqlGateway(Path(state["source_path"]), Path(state["zones_path"]), self.tracer, self.budget,
                                  self.limits.sql)
            if state.get("drift", {}).get("proceed"):
                self.apply_drift_decision(state["drift"])
        return self._gw

    def apply_drift_decision(self, drift: dict[str, Any]) -> None:
        dec = DriftDecision.model_validate(drift["decision"])
        self._gw.create_trips_view(policy.trips_view_select(self.contract, dec, drift.get("vendor_physical")))

    # ---- model -----------------------------------------------------------
    def llm(self) -> LLMClient:
        if self._llm is None:
            if self.provider_override is not None:
                provider = self.provider_override
            elif self.model_id == "mock":
                provider = MockProvider(MOCK_RESPONDERS)
            else:
                provider = BedrockProvider(self.limits.llm["region"])
            prices = load_model_prices()
            p = prices.get(self.model_id)
            price = Price(p["input"], p["output"]) if p else None
            self._llm = LLMClient(provider, self.model_id, price, self.ledger, self.budget, self.tracer,
                                  self.limits.llm, self.limits.run["max_invalid_output_reasks"])
        return self._llm

    def close(self) -> None:
        if self._gw is not None:
            self._gw.close()
            self._gw = None
