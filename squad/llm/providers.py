"""Model providers: Amazon Bedrock (Converse API) and an offline mock.

A provider only sends messages and returns text + token usage. Budgets, spend, tracing and
validation live in LLMClient, so no provider can bypass them.
"""

from __future__ import annotations

import os
import time
from dataclasses import dataclass
from typing import Any, Callable, Protocol

from squad.errors import ModelCallFailed


@dataclass
class ProviderResponse:
    text: str
    tokens_in: int
    tokens_out: int
    latency_ms: int
    stop_reason: str
    raw: dict[str, Any]
    source: str  # live | mock


class Provider(Protocol):
    def complete(self, model_id: str, system: str, user: str, max_tokens: int, temperature: float,
                 mock_context: Any = None) -> ProviderResponse: ...


class BedrockProvider:
    """Bedrock Converse. Credentials come from the standard AWS environment variables
    (loaded from the repo's .env); they are never logged."""

    def __init__(self, region: str):
        import boto3
        from botocore.config import Config

        self.client = boto3.client(
            "bedrock-runtime", region_name=region,
            config=Config(read_timeout=120, connect_timeout=10, retries={"max_attempts": 2, "mode": "standard"}),
        )

    def complete(self, model_id: str, system: str, user: str, max_tokens: int, temperature: float,
                 mock_context: Any = None) -> ProviderResponse:
        from botocore.exceptions import BotoCoreError, ClientError

        attempts = [
            {"system": True, "temperature": True},
            {"system": False, "temperature": False},  # some models reject one or the other
        ]
        last_err: Exception | None = None
        for a in attempts:
            kwargs: dict[str, Any] = {
                "modelId": model_id,
                "messages": [{"role": "user", "content": [{"text": user if a["system"] else f"{system}\n\n{user}"}]}],
                "inferenceConfig": {"maxTokens": max_tokens, **({"temperature": temperature} if a["temperature"] else {})},
            }
            if a["system"]:
                kwargs["system"] = [{"text": system}]
            start = time.time()
            try:
                r = self.client.converse(**kwargs)
            except ClientError as e:
                last_err = e
                if e.response.get("Error", {}).get("Code") == "ValidationException":
                    continue  # retry once with the compatible shape
                raise ModelCallFailed(f"{model_id}: {e.response.get('Error', {}).get('Code')}: {str(e)[:200]}") from e
            except BotoCoreError as e:
                raise ModelCallFailed(f"{model_id}: {type(e).__name__}: {str(e)[:200]}") from e
            blocks = r.get("output", {}).get("message", {}).get("content", [])
            text = "".join(b.get("text", "") for b in blocks)  # reasoning blocks are ignored
            usage = r.get("usage", {})
            return ProviderResponse(
                text=text, tokens_in=int(usage.get("inputTokens", 0)), tokens_out=int(usage.get("outputTokens", 0)),
                latency_ms=int((time.time() - start) * 1000), stop_reason=r.get("stopReason", ""),
                raw={"stopReason": r.get("stopReason"), "usage": usage,
                     "content_block_types": [list(b.keys())[0] for b in blocks]},
                source="live",
            )
        raise ModelCallFailed(f"{model_id}: request rejected: {str(last_err)[:300]}")


MockResponder = Callable[[str, Any], str]  # (purpose, mock_context) -> response text


class MockProvider:
    """Deterministic offline model for tests and the credential-free README demo.
    Responses are produced by responders registered per purpose; they are labelled
    `source: mock` everywhere so they are never mistaken for real model output."""

    def __init__(self, responders: dict[str, MockResponder]):
        self.responders = responders

    def complete(self, model_id: str, system: str, user: str, max_tokens: int, temperature: float,
                 mock_context: Any = None) -> ProviderResponse:
        purpose = mock_context["purpose"] if isinstance(mock_context, dict) else "default"
        responder = self.responders.get(purpose)
        if responder is None:
            raise ModelCallFailed(f"mock has no responder for purpose '{purpose}'")
        text = responder(purpose, mock_context)
        return ProviderResponse(text=text, tokens_in=len(system + user) // 4, tokens_out=len(text) // 4,
                                latency_ms=0, stop_reason="end_turn", raw={}, source="mock")


def have_aws_credentials() -> bool:
    return bool(os.environ.get("AWS_ACCESS_KEY_ID") and os.environ.get("AWS_SECRET_ACCESS_KEY"))
