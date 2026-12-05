"""Append-only flight recorder for trace steps."""
import json
import sqlite3
from typing import Any

from kintsugi.store.hashchain import append_hash, verify_chain


class Recorder:
    """Persist and verify a trace's immutable sequence of steps."""

    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection

    def append(self, trace_id: str, run_id: str, step: dict[str, Any]) -> dict[str, Any]:
        """Append a step after the latest persisted hash."""
        rows = self.connection.execute(
            "SELECT data FROM trace_steps WHERE trace_id=? ORDER BY idx", (trace_id,)
        ).fetchall()
        previous = json.loads(rows[-1][0]).get("hash", "") if rows else ""
        hashed = append_hash(step, previous)
        self.connection.execute(
            "INSERT INTO trace_steps(trace_id,run_id,idx,data) VALUES(?,?,?,?)",
            (
                trace_id,
                run_id,
                int(hashed.get("idx", len(rows))),
                json.dumps(hashed, sort_keys=True),
            ),
        )
        self.connection.commit()
        return hashed

    def steps(self, trace_id: str) -> list[dict[str, Any]]:
        """Read a trace's steps in append order."""
        rows = self.connection.execute(
            "SELECT data FROM trace_steps WHERE trace_id=? ORDER BY idx", (trace_id,)
        ).fetchall()
        return [json.loads(row[0]) for row in rows]

    def verify(self, trace_id: str) -> bool:
        """Verify the trace's hash chain."""
        return verify_chain(self.steps(trace_id))
