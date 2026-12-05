"""SQLite database initialization and migration runner."""
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from kintsugi.config import get_settings
from kintsugi.domain.enums import RunStatus
from kintsugi.domain.models import Run


def connect() -> sqlite3.Connection:
    """Open a configured SQLite connection."""
    connection = sqlite3.connect(get_settings().database_path, check_same_thread=False)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA journal_mode=WAL")
    connection.execute("PRAGMA foreign_keys=ON")
    return connection

def migrate(connection: sqlite3.Connection) -> None:
    """Apply SQL migrations in lexical order."""
    root = Path(__file__).parent / "migrations"
    connection.execute("CREATE TABLE IF NOT EXISTS schema_migrations (name TEXT PRIMARY KEY)")
    for path in sorted(root.glob("*.sql")):
        applied = connection.execute(
            "SELECT 1 FROM schema_migrations WHERE name=?", (path.name,)
        ).fetchone()
        if applied:
            continue
        connection.executescript(path.read_text())
        connection.execute("INSERT INTO schema_migrations(name) VALUES (?)", (path.name,))
    connection.commit()


def recover_interrupted(connection: sqlite3.Connection) -> int:
    """Mark persisted running runs interrupted after an unclean restart."""
    rows = connection.execute("SELECT id,data FROM runs WHERE status='running'").fetchall()
    for row in rows:
        run = Run.model_validate_json(row["data"])
        run.status = RunStatus.INTERRUPTED
        data = run.model_dump_json()
        connection.execute(
            "UPDATE runs SET data=?, status=? WHERE id=?",
            (data, str(run.status), row["id"]),
        )
    connection.commit()
    return len(rows)

@contextmanager
def session() -> Iterator[sqlite3.Connection]:
    """Yield a database connection and close it afterward."""
    conn = connect()
    try:
        migrate(conn)
        yield conn
    finally:
        conn.close()
