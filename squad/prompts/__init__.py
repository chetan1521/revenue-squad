"""Versioned prompt templates. The trace records each prompt's name and content hash."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from squad.harness.trace import sha256_text

_DIR = Path(__file__).parent


@lru_cache(maxsize=None)
def load_prompt(name: str) -> tuple[str, str]:
    """Return (text, short hash) for squad/prompts/<name>.md."""
    text = (_DIR / f"{name}.md").read_text(encoding="utf-8").strip()
    return text, sha256_text(text)[:12]
