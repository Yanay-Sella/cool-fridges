import json
import os
import sqlite3
from pathlib import Path

SCHEMA_PATH = Path(__file__).with_name("schema.sql")
SEED_PATH = Path(__file__).with_name("seed.json")


def db_path() -> Path:
    # Read on every call so tests can point DB_PATH at a temporary file.
    return Path(os.environ.get("DB_PATH", "/data/cool-fridges.db"))


def connect() -> sqlite3.Connection:
    # check_same_thread=False: FastAPI may open the connection and run the route on different
    # worker threads. Each request still uses its own connection, one step at a time.
    conn = sqlite3.connect(db_path(), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def get_conn():
    """FastAPI dependency: one connection per request, always closed."""
    conn = connect()
    try:
        yield conn
    finally:
        conn.close()


def init_db() -> None:
    """Create the database file if needed, apply schema.sql and load the seed (all idempotent)."""
    db_path().parent.mkdir(parents=True, exist_ok=True)
    conn = connect()
    try:
        conn.executescript(SCHEMA_PATH.read_text())
        with conn:  # one transaction: the seed is loaded completely or not at all
            seed_if_empty(conn)
    finally:
        conn.close()


def seed_if_empty(conn: sqlite3.Connection) -> None:
    """Load branches, fridges, loggers and assignments from seed.json, only into an empty database."""
    if conn.execute("SELECT COUNT(*) FROM branches").fetchone()[0] > 0:
        return

    seed = json.loads(SEED_PATH.read_text())

    fridge_ids = {}  # (branch name, fridge name) -> fridge id
    for branch in seed["branches"]:
        branch_id = conn.execute(
            "INSERT INTO branches (name) VALUES (?)", (branch["name"],)
        ).lastrowid
        for fridge_name in branch["fridges"]:
            fridge_ids[(branch["name"], fridge_name)] = conn.execute(
                "INSERT INTO fridges (branch_id, name) VALUES (?, ?)", (branch_id, fridge_name)
            ).lastrowid

    for logger in seed["loggers"]:
        conn.execute(
            "INSERT INTO loggers (id, unit, date_order) VALUES (?, ?, ?)",
            (logger["id"], logger["unit"], logger["date_order"]),
        )

    for a in seed["assignments"]:
        conn.execute(
            "INSERT INTO logger_assignments (logger_id, fridge_id, start_date, end_date)"
            " VALUES (?, ?, ?, ?)",
            (a["logger"], fridge_ids[(a["branch"], a["fridge"])], a["start_date"], a["end_date"]),
        )
