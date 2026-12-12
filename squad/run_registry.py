"""Registry of runs, so `run --month X` resumes the latest unfinished run for the same input."""

from __future__ import annotations

import sqlite3
import time
from pathlib import Path


class RunRegistry:
    def __init__(self, db: Path):
        db.parent.mkdir(parents=True, exist_ok=True)
        self.con = sqlite3.connect(db, check_same_thread=False)
        self.con.execute("""CREATE TABLE IF NOT EXISTS squad_runs (
            run_id TEXT PRIMARY KEY, month TEXT, label TEXT, source_hash TEXT, model_id TEXT,
            status TEXT, created REAL, updated REAL)""")
        self.con.commit()

    def find_resumable(self, label: str, source_hash: str, model_id: str) -> str | None:
        row = self.con.execute(
            "SELECT run_id FROM squad_runs WHERE label=? AND source_hash=? AND model_id=? AND status='RUNNING' "
            "ORDER BY created DESC LIMIT 1", (label, source_hash, model_id)).fetchone()
        return row[0] if row else None

    def start(self, run_id: str, month: str, label: str, source_hash: str, model_id: str) -> None:
        now = time.time()
        self.con.execute("INSERT OR REPLACE INTO squad_runs VALUES (?,?,?,?,?,?,?,?)",
                         (run_id, month, label, source_hash, model_id, "RUNNING", now, now))
        self.con.commit()

    def finish(self, run_id: str, status: str) -> None:
        self.con.execute("UPDATE squad_runs SET status=?, updated=? WHERE run_id=?", (status, time.time(), run_id))
        self.con.commit()

    def close(self) -> None:
        self.con.close()
