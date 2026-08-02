from __future__ import annotations

import sqlite3
from pathlib import Path
from .agent_models import AgentRun


class RunStore:
    def __init__(self, path: Path):
        self.connection = sqlite3.connect(path)
        self.connection.execute("CREATE TABLE IF NOT EXISTS runs (id TEXT PRIMARY KEY, payload TEXT NOT NULL)")
        self.connection.execute("CREATE TABLE IF NOT EXISTS audit (sequence INTEGER PRIMARY KEY AUTOINCREMENT, run_id TEXT NOT NULL, event TEXT NOT NULL, actor TEXT NOT NULL, occurred_at TEXT NOT NULL)")

    def save(self, run: AgentRun):
        self.connection.execute("INSERT OR REPLACE INTO runs(id,payload) VALUES (?,?)", (run.id, run.model_dump_json()))
        self.connection.commit()

    def load(self, run_id: str) -> AgentRun:
        row = self.connection.execute("SELECT payload FROM runs WHERE id=?", (run_id,)).fetchone()
        if not row:
            raise KeyError(f"unknown run: {run_id}")
        return AgentRun.model_validate_json(row[0])

    def audit(self, run_id: str, event: str, actor: str, occurred_at: str):
        self.connection.execute("INSERT INTO audit(run_id,event,actor,occurred_at) VALUES (?,?,?,?)",
                                (run_id, event, actor, occurred_at))
        self.connection.commit()

    def history(self, run_id: str) -> list[dict]:
        rows = self.connection.execute("SELECT sequence,event,actor,occurred_at FROM audit WHERE run_id=? ORDER BY sequence", (run_id,)).fetchall()
        return [{"sequence": row[0], "event": row[1], "actor": row[2], "occurred_at": row[3]} for row in rows]
