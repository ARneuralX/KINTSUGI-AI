"""SQLite repository for reusable defense antibodies."""
import json
import sqlite3
from collections.abc import Sequence

from kintsugi.domain.models import Antibody


class AntibodyRepository:
    """Persist and enumerate validated antibody models."""

    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection

    def save(self, antibody: Antibody) -> None:
        """Insert or replace one antibody by its stable ID."""
        self.connection.execute(
            "INSERT OR REPLACE INTO antibodies(id,data) VALUES(?,?)",
            (antibody.id, antibody.model_dump_json()),
        )
        self.connection.commit()

    def list(self) -> list[Antibody]:
        """Return antibodies ordered by ID."""
        rows = self.connection.execute("SELECT data FROM antibodies ORDER BY id").fetchall()
        return [Antibody.model_validate(json.loads(row[0])) for row in rows]

    def import_items(self, items: Sequence[Antibody]) -> int:
        """Validate and persist a collection of imported antibodies."""
        for item in items:
            self.save(item)
        return len(items)
