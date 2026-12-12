"""Budget governor: one object that tracks every run budget and stops the run on breach."""

from __future__ import annotations

import time
from typing import Any

from squad.errors import BudgetExceeded


class BudgetGovernor:
    def __init__(self, run_limits: dict[str, Any], sql_limits: dict[str, Any], per_run_cap_usd: float):
        self.lim = run_limits
        self.sql_lim = sql_limits
        self.per_run_cap_usd = per_run_cap_usd
        self.started = time.time()
        self.steps = 0
        self.llm_calls = 0
        self.tokens = 0
        self.cost_usd = 0.0
        self.sql_calls: dict[str, int] = {}

    def _check_wall(self) -> None:
        if time.time() - self.started > self.lim["max_wall_seconds"]:
            raise BudgetExceeded(f"wall clock exceeded {self.lim['max_wall_seconds']}s")

    def charge_step(self) -> None:
        self.steps += 1
        self._check_wall()
        if self.steps > self.lim["max_steps"]:
            raise BudgetExceeded(f"step limit {self.lim['max_steps']} exceeded")

    def charge_sql(self, agent: str) -> None:
        self._check_wall()
        n = self.sql_calls.get(agent, 0) + 1
        if n > self.sql_lim["max_calls_per_agent"]:
            raise BudgetExceeded(f"{agent}: SQL call limit {self.sql_lim['max_calls_per_agent']} exceeded")
        self.sql_calls[agent] = n

    def authorise_llm_call(self) -> None:
        self._check_wall()
        if self.llm_calls + 1 > self.lim["max_llm_calls"]:
            raise BudgetExceeded(f"model call limit {self.lim['max_llm_calls']} exceeded")
        if self.tokens >= self.lim["max_tokens_total"]:
            raise BudgetExceeded(f"token limit {self.lim['max_tokens_total']} exceeded")

    def record_llm_call(self, tokens_in: int, tokens_out: int, cost_usd: float) -> None:
        self.llm_calls += 1
        self.tokens += tokens_in + tokens_out
        self.cost_usd += cost_usd

    def export(self) -> dict[str, Any]:
        """Counters persisted in the graph state, so a resumed run keeps what it already spent."""
        return {"steps": self.steps, "llm_calls": self.llm_calls, "tokens": self.tokens,
                "cost_usd": self.cost_usd, "sql_calls": dict(self.sql_calls)}

    def restore(self, saved: dict[str, Any] | None) -> None:
        if not saved:
            return
        self.steps = int(saved.get("steps", 0))
        self.llm_calls = int(saved.get("llm_calls", 0))
        self.tokens = int(saved.get("tokens", 0))
        self.cost_usd = float(saved.get("cost_usd", 0.0))
        self.sql_calls = dict(saved.get("sql_calls", {}))

    def snapshot(self) -> dict[str, Any]:
        return {
            "steps": [self.steps, self.lim["max_steps"]],
            "llm_calls": [self.llm_calls, self.lim["max_llm_calls"]],
            "tokens": [self.tokens, self.lim["max_tokens_total"]],
            "cost_usd": [round(self.cost_usd, 6), self.per_run_cap_usd],
            "wall_seconds": [round(time.time() - self.started, 1), self.lim["max_wall_seconds"]],
            "sql_calls": dict(self.sql_calls),
        }
