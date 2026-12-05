"""Persistent shield decision audit log."""
import json
import sqlite3
from typing import Any


class AuditLog:
    """Append and query shield decisions."""

    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection
        self.connection.execute(
            "CREATE TABLE IF NOT EXISTS shield_audit "
            "(id INTEGER PRIMARY KEY AUTOINCREMENT, agent_id TEXT, data TEXT NOT NULL)"
        )

    def append(self, agent_id: str, decision: dict[str, Any]) -> None:
        """Persist one decision."""
        self.connection.execute(
            "INSERT INTO shield_audit(agent_id,data) VALUES(?,?)",
            (agent_id, json.dumps(decision, sort_keys=True)),
        )
        self.connection.commit()

    def list(self, agent_id: str) -> list[dict[str, Any]]:
        """Return an agent's audit decisions in insertion order."""
        rows = self.connection.execute(
            "SELECT data FROM shield_audit WHERE agent_id=? ORDER BY id", (agent_id,)
        ).fetchall()
        return [json.loads(row[0]) for row in rows]
