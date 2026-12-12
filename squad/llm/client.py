"""LLMClient: the only way an agent reaches a model.

Per call, in order:
 1. run budget check (call count, tokens, wall clock);
 2. spend ledger pre-authorisation with a worst-case cost (prompt estimate + full max_tokens);
 3. provider call;
 4. actual cost recorded to the ledger and the run budget;
 5. full prompt, raw response, tokens, cost, latency recorded in the trace (as blobs);
 6. JSON extraction + schema validation; one re-ask with the error on failure, then fail closed.
"""

from __future__ import annotations

import json
import re
from typing import Any, TypeVar

from pydantic import BaseModel, ValidationError

from squad.errors import InvalidModelOutput, SpendCapExceeded
from squad.harness.budget import BudgetGovernor
from squad.harness.ledger import Price, SpendLedger, estimate_tokens
from squad.harness.trace import Tracer
from squad.llm.providers import Provider

T = TypeVar("T", bound=BaseModel)

_FENCE = re.compile(r"```(?:json)?\s*(.*?)```", re.S)


def extract_json(text: str) -> Any:
    """Find the JSON object in a model reply (models wrap it in prose or code fences)."""
    candidates = [m.group(1) for m in _FENCE.finditer(text)] + [text]
    for c in candidates:
        start, end = c.find("{"), c.rfind("}")
        if start != -1 and end > start:
            try:
                # strict=False tolerates raw newlines inside strings (common when models emit SQL)
                return json.loads(c[start:end + 1], strict=False)
            except json.JSONDecodeError:
                continue
    raise ValueError("no JSON object found in the reply")


class LLMClient:
    def __init__(self, provider: Provider, model_id: str, price: Price | None, ledger: SpendLedger,
                 budget: BudgetGovernor, tracer: Tracer, llm_limits: dict[str, Any], max_reasks: int = 1):
        if price is None:
            # a model we can't price is a model we can't bound; refuse to use it
            raise SpendCapExceeded(f"no price configured for model '{model_id}'; add it to config/models.yaml")
        self.provider = provider
        self.model_id = model_id
        self.price = price
        self.ledger = ledger
        self.budget = budget
        self.tracer = tracer
        self.max_tokens = int(llm_limits["max_output_tokens"])
        self.temperature = float(llm_limits["temperature"])
        self.max_reasks = max_reasks

    def _one_call(self, agent: str, purpose: str, system: str, user: str, mock_context: Any,
                  reask_of: str | None) -> tuple[str, str]:
        self.budget.authorise_llm_call()
        worst = self.price.cost(estimate_tokens(system + user), self.max_tokens)
        self.ledger.authorise(worst, run_spent=self.budget.cost_usd, run_cap=self.budget.per_run_cap_usd)
        call_id = self.tracer.next_id("l")
        messages_ref = self.tracer.blob({"system": system, "user": user})
        try:
            r = self.provider.complete(self.model_id, system, user, self.max_tokens, self.temperature, mock_context)
        except Exception as e:
            self.tracer.event("tool.llm", call_id=call_id, agent=agent, purpose=purpose, model_id=self.model_id,
                              status="error", error=f"{type(e).__name__}: {str(e)[:300]}", messages_ref=messages_ref,
                              reask_of=reask_of)
            raise
        cost = 0.0 if r.source == "mock" else self.price.cost(r.tokens_in, r.tokens_out)
        if r.source != "mock":
            self.ledger.record(self.model_id, r.tokens_in, r.tokens_out, cost, run_id=self.tracer.run_id,
                               agent=agent, purpose=purpose)
        self.budget.record_llm_call(r.tokens_in, r.tokens_out, cost)
        self.tracer.event(
            "tool.llm", call_id=call_id, agent=agent, purpose=purpose, model_id=self.model_id,
            params={"max_tokens": self.max_tokens, "temperature": self.temperature},
            status="ok", source=r.source, stop_reason=r.stop_reason, tokens_in=r.tokens_in, tokens_out=r.tokens_out,
            cost_usd=round(cost, 8), latency_ms=r.latency_ms, messages_ref=messages_ref,
            raw_response_ref=self.tracer.blob({"text": r.text, "meta": r.raw}), reask_of=reask_of,
            budget=self.budget.snapshot(),
        )
        return r.text, call_id

    def call(self, agent: str, purpose: str, system: str, user: str, schema: type[T],
             mock_context: Any = None) -> tuple[T, str]:
        """Return (validated output, call_id of the accepted response)."""
        text, call_id = self._one_call(agent, purpose, system, user, mock_context, None)
        for attempt in range(self.max_reasks + 1):
            try:
                parsed = schema.model_validate(extract_json(text))
                self.tracer.event("llm.validated", call_id=call_id, agent=agent, schema=schema.__name__, valid=True)
                return parsed, call_id
            except (ValueError, ValidationError) as e:
                err = str(e)[:500]
                self.tracer.event("llm.validated", call_id=call_id, agent=agent, schema=schema.__name__,
                                  valid=False, error=err)
                if attempt >= self.max_reasks:
                    raise InvalidModelOutput(f"{agent}/{purpose}: invalid output after {attempt + 1} attempt(s): {err[:200]}") from e
                reask_user = (f"{user}\n\nYour previous reply could not be used: {err[:300]}\n"
                              "Reply again with ONLY a single valid JSON object matching the required format.")
                text, call_id = self._one_call(agent, purpose, system, reask_user, mock_context, call_id)
        raise InvalidModelOutput("unreachable")
