import os
import sqlite3
from pathlib import Path

SCHEMA_PATH = Path(__file__).with_name("schema.sql")


def db_path() -> Path:
    # Read on every call so tests can point DB_PATH at a temporary file.
    return Path(os.environ.get("DB_PATH", "/data/cool-fridges.db"))


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(db_path())
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db() -> None:
    """Create the database file if needed and apply schema.sql (idempotent)."""
    db_path().parent.mkdir(parents=True, exist_ok=True)
    conn = connect()
    try:
        conn.executescript(SCHEMA_PATH.read_text())
    finally:
        conn.close()
