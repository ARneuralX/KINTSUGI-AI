"""Shared FastAPI dependencies."""
import sqlite3
from collections.abc import Iterator

from kintsugi.store.db import session


def get_db() -> Iterator[sqlite3.Connection]:
    """Provide a migrated SQLite connection."""
    with session() as connection:
        yield connection
