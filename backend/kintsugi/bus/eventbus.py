"""SQLite-backed monotonic event persistence."""
import json
import sqlite3
from typing import Any

from kintsugi.domain.enums import RunMode
from kintsugi.domain.events import Event


class EventBus:
    """Persist and replay run events in sequence order."""

    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection

    def publish(self, run_id: str, mode: RunMode, event_type: str,
                data: dict[str, Any]) -> Event:
        """Persist the next event for the run and return its envelope."""
        row = self.connection.execute(
            "SELECT COALESCE(MAX(seq), 0) + 1 FROM events WHERE run_id=?", (run_id,)
        ).fetchone()
        event = Event(seq=int(row[0]), run_id=run_id, mode=mode, type=event_type, data=data)
        self.connection.execute(
            "INSERT INTO events(run_id,seq,data) VALUES(?,?,?)",
            (run_id, event.seq, event.model_dump_json()),
        )
        self.connection.commit()
        return event

    def replay(self, run_id: str, after: int = 0) -> list[Event]:
        """Return events after the provided sequence cursor."""
        rows = self.connection.execute(
            "SELECT data FROM events WHERE run_id=? AND seq>? ORDER BY seq", (run_id, after)
        ).fetchall()
        return [Event.model_validate(json.loads(row[0])) for row in rows]
