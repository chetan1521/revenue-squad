"""Persistent LLM spend ledger with a hard cap.

Every model call is pre-authorised against the ledger using a worst-case cost estimate
(estimated input tokens + the full max_output_tokens). A call that could push total
spend over the working cap is refused before it is sent. Actual cost is recorded after
the call. The ledger is append-only JSONL so a crash can't lose recorded spend.
"""

from __future__ import annotations

import json
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from squad.errors import SpendCapExceeded

_LOCK = threading.Lock()


@dataclass(frozen=True)
class Price:
    input_per_m: float
    output_per_m: float

    def cost(self, tokens_in: int, tokens_out: int) -> float:
        return tokens_in * self.input_per_m / 1e6 + tokens_out * self.output_per_m / 1e6


def estimate_tokens(text: str) -> int:
    """Conservative token estimate: ~3 characters per token (over-estimates for English)."""
    return max(1, len(text) // 3 + 1)


class SpendLedger:
    def __init__(self, path: Path, hard_cap_usd: float, working_cap_usd: float):
        if working_cap_usd > hard_cap_usd:
            raise ValueError("working cap must not exceed hard cap")
        self.path = path
        self.hard_cap = hard_cap_usd
        self.working_cap = working_cap_usd
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def total_spent(self) -> float:
        if not self.path.exists():
            return 0.0
        total = 0.0
        with open(self.path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    total += float(json.loads(line)["cost_usd"])
        return total

    def authorise(self, worst_case_cost: float, run_spent: float = 0.0, run_cap: float | None = None) -> None:
        """Raise SpendCapExceeded if the worst-case cost of the next call could break a cap."""
        with _LOCK:
            spent = self.total_spent()
            if spent + worst_case_cost > self.working_cap:
                raise SpendCapExceeded(
                    f"call blocked: spent ${spent:.4f} + worst case ${worst_case_cost:.4f} "
                    f"> working cap ${self.working_cap:.2f}"
                )
            if run_cap is not None and run_spent + worst_case_cost > run_cap:
                raise SpendCapExceeded(
                    f"call blocked: run spent ${run_spent:.4f} + worst case ${worst_case_cost:.4f} "
                    f"> per-run cap ${run_cap:.2f}"
                )

    def record(self, model_id: str, tokens_in: int, tokens_out: int, cost_usd: float, **meta: Any) -> None:
        entry = {
            "ts": time.time(),
            "model_id": model_id,
            "tokens_in": tokens_in,
            "tokens_out": tokens_out,
            "cost_usd": round(cost_usd, 8),
            **meta,
        }
        with _LOCK, open(self.path, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")

    def summary(self) -> dict[str, Any]:
        by_model: dict[str, dict[str, float]] = {}
        if self.path.exists():
            with open(self.path, encoding="utf-8") as f:
                for line in f:
                    if not line.strip():
                        continue
                    e = json.loads(line)
                    m = by_model.setdefault(e["model_id"], {"calls": 0, "tokens_in": 0, "tokens_out": 0, "cost_usd": 0.0})
                    m["calls"] += 1
                    m["tokens_in"] += e["tokens_in"]
                    m["tokens_out"] += e["tokens_out"]
                    m["cost_usd"] += e["cost_usd"]
        return {
            "total_usd": round(sum(m["cost_usd"] for m in by_model.values()), 6),
            "working_cap_usd": self.working_cap,
            "hard_cap_usd": self.hard_cap,
            "by_model": by_model,
        }
