"""Content-addressed persistent LLM response cache."""
import hashlib
import json
import sqlite3
from typing import Any


class ResponseCache:
    """Store deterministic request-response pairs in SQLite."""

    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection
        self.connection.execute(
            "CREATE TABLE IF NOT EXISTS llm_cache (key TEXT PRIMARY KEY, response TEXT NOT NULL)"
        )

    @staticmethod
    def key(request: dict[str, Any]) -> str:
        """Hash canonical JSON request content."""
        content = json.dumps(request, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(content.encode()).hexdigest()

    def get(self, request: dict[str, Any]) -> dict[str, Any] | None:
        """Return a cached response, if present."""
        row = self.connection.execute(
            "SELECT response FROM llm_cache WHERE key=?", (self.key(request),)
        ).fetchone()
        return json.loads(row[0]) if row else None

    def put(self, request: dict[str, Any], response: dict[str, Any]) -> None:
        """Persist a response for the canonical request key."""
        self.connection.execute(
            "INSERT OR REPLACE INTO llm_cache(key,response) VALUES(?,?)",
            (self.key(request), json.dumps(response, sort_keys=True)),
        )
        self.connection.commit()
