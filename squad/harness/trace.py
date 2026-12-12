"""Run trace: append-only JSONL events, spans and content-addressed blobs.

Every SQL call, model call, check, decision and guardrail hit is written here by the
harness wrappers, never by agents, so the trace is complete by construction.
Large payloads (full prompts, raw responses, full results) go to blobs/<sha256>.json and
are referenced by hash, keeping trace.jsonl small and readable.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import re
import threading
import time
from pathlib import Path
from typing import Any, Iterator

_SECRET_PATTERNS = [re.compile(r"AKIA[0-9A-Z]{16}"), re.compile(r"(?i)aws_secret_access_key\s*[=:]\s*\S+")]


def _redact(text: str) -> str:
    for p in _SECRET_PATTERNS:
        text = p.sub("[REDACTED]", text)
    return text


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


class Tracer:
    def __init__(self, run_dir: Path, run_id: str):
        self.run_dir = run_dir
        self.run_id = run_id
        self.path = run_dir / "trace.jsonl"
        self.blob_dir = run_dir / "blobs"
        self.blob_dir.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._span_stack: list[str] = []
        self._counters = {"c": 0, "l": 0, "s": 0, "d": 0}
        self.listeners: list = []  # called with each event after it is written (e.g. the live run log)
        self._resume_counters()

    # ---- ids -------------------------------------------------------------
    def _resume_counters(self) -> None:
        """Continue id sequences after a resume so ids stay unique within one run."""
        if not self.path.exists():
            return
        for line in self.path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            e = json.loads(line)
            for key in ("call_id", "span_id", "decision_id"):
                v = e.get(key)
                if isinstance(v, str) and v[:1] in self._counters and v[1:].isdigit():
                    self._counters[v[0]] = max(self._counters[v[0]], int(v[1:]))

    def next_id(self, prefix: str) -> str:
        with self._lock:
            self._counters[prefix] += 1
            return f"{prefix}{self._counters[prefix]}"

    # ---- writing ---------------------------------------------------------
    def blob(self, payload: Any) -> str:
        text = _redact(json.dumps(payload, default=str, ensure_ascii=False, indent=1))
        digest = sha256_text(text)
        p = self.blob_dir / f"{digest}.json"
        if not p.exists():
            p.write_text(text, encoding="utf-8")
        return digest

    def event(self, type_: str, **fields: Any) -> dict[str, Any]:
        rec = {
            "ts": round(time.time(), 3),
            "run_id": self.run_id,
            "type": type_,
            "span_id": self._span_stack[-1] if self._span_stack else None,
            **fields,
        }
        line = _redact(json.dumps(rec, default=str, ensure_ascii=False))
        with self._lock, open(self.path, "a", encoding="utf-8") as f:
            f.write(line + "\n")
        for listener in self.listeners:
            try:
                listener(json.loads(line))  # the redacted record, exactly as stored
            except Exception:  # noqa: BLE001 - logging must never break a run
                pass
        return rec

    @contextlib.contextmanager
    def span(self, name: str, **fields: Any) -> Iterator[str]:
        span_id = self.next_id("s")
        parent = self._span_stack[-1] if self._span_stack else None
        start = time.time()
        self.event("span.start", name=name, new_span_id=span_id, parent_span_id=parent, **fields)
        self._span_stack.append(span_id)
        status = "ok"
        try:
            yield span_id
        except BaseException as exc:
            status = f"error: {type(exc).__name__}"
            raise
        finally:
            self._span_stack.pop()
            self.event("span.end", name=name, ended_span_id=span_id, status=status,
                       duration_ms=int((time.time() - start) * 1000))

    # ---- reading ---------------------------------------------------------
    def events(self) -> list[dict[str, Any]]:
        if not self.path.exists():
            return []
        return [json.loads(l) for l in self.path.read_text(encoding="utf-8").splitlines() if l.strip()]
