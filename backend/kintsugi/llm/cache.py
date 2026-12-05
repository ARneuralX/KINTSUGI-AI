"""Content-addressed response caching for SQLite tests and local disk runs."""

import hashlib
import json
import sqlite3
from pathlib import Path
from typing import Any, cast


class ResponseCache:
    """Store provider outputs under a SHA-256 key of the complete request."""

    def __init__(
        self,
        connection: sqlite3.Connection | None = None,
        directory: str | Path = ".llm_cache",
        enabled: bool = True,
    ) -> None:
        self.connection = connection
        self.directory = Path(directory)
        self.enabled = enabled
        if self.connection is not None:
            self.connection.execute(
                "CREATE TABLE IF NOT EXISTS llm_cache "
                "(key TEXT PRIMARY KEY, response TEXT NOT NULL)"
            )

    @staticmethod
    def key(request: dict[str, Any]) -> str:
        """Hash canonical request JSON without involving any authorization headers."""
        content = json.dumps(request, sort_keys=True, separators=(",", ":"), default=str)
        return hashlib.sha256(content.encode()).hexdigest()

    def get(self, request: dict[str, Any]) -> dict[str, Any] | None:
        """Return a matching cached response, if enabled and present."""
        if not self.enabled:
            return None
        key = self.key(request)
        if self.connection is not None:
            row = self.connection.execute(
                "SELECT response FROM llm_cache WHERE key=?", (key,)
            ).fetchone()
            return json.loads(row[0]) if row else None
        try:
            return cast(
                dict[str, Any],
                json.loads((self.directory / f"{key}.json").read_text(encoding="utf-8")),
            )
        except FileNotFoundError:
            return None

    def put(self, request: dict[str, Any], response: dict[str, Any]) -> None:
        """Persist a response without writing API keys or headers to disk."""
        if not self.enabled:
            return
        key = self.key(request)
        content = json.dumps(response, sort_keys=True, separators=(",", ":"), default=str)
        if self.connection is not None:
            self.connection.execute(
                "INSERT OR REPLACE INTO llm_cache(key,response) VALUES(?,?)", (key, content)
            )
            self.connection.commit()
            return
        self.directory.mkdir(parents=True, exist_ok=True)
        target = self.directory / f"{key}.json"
        temporary = target.with_suffix(".tmp")
        temporary.write_text(content, encoding="utf-8")
        temporary.replace(target)
