"""Input hashing and atomic writes."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from squad.errors import IntegrityError
from squad.harness.trace import sha256_file


def hash_inputs(paths: dict[str, Path]) -> dict[str, str]:
    return {name: sha256_file(p) for name, p in paths.items()}


def verify_unchanged(recorded: dict[str, str], paths: dict[str, Path]) -> None:
    now = hash_inputs(paths)
    changed = [k for k, v in recorded.items() if now.get(k) != v]
    if changed:
        raise IntegrityError(f"inputs changed during the run: {changed}")


def atomic_write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    tmp.replace(path)


def atomic_write_json(path: Path, obj: Any) -> None:
    atomic_write_text(path, json.dumps(obj, indent=2, default=str))
