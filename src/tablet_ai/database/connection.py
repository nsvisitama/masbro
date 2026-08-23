"""SQLite connection helpers.

One connection per request (SQLite handles concurrent readers fine; the
write volume here — metrics snapshots, action logs — is low enough that
per-call connections are simpler and safer than managing a shared
connection across the async event loop).
"""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from tablet_ai.agent import config


def init_db(db_path: Path | None = None, schema_path: Path | None = None) -> None:
    """Create the DB file and apply schema.sql if tables don't exist yet."""
    db_path = db_path or config.DB_PATH
    schema_path = schema_path or config.SCHEMA_PATH
    db_path.parent.mkdir(parents=True, exist_ok=True)
    schema_sql = schema_path.read_text()
    with sqlite3.connect(str(db_path)) as conn:
        conn.executescript(schema_sql)
        conn.commit()


@contextmanager
def get_connection(db_path: Path | None = None) -> Iterator[sqlite3.Connection]:
    db_path = db_path or config.DB_PATH
    conn = sqlite3.connect(str(db_path), timeout=config.QUERY_TIMEOUT_S)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()
