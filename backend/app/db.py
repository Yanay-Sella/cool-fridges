import json
import os
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

SCHEMA_PATH = Path(__file__).with_name("schema.sql")
SEED_PATH = Path(__file__).with_name("seed.json")

# Local-only credentials, matching docker-compose.yml. The default fits a native run against `docker compose up db`.
DEFAULT_DATABASE_URL = "postgresql://cool:cool@localhost:5433/cool_fridges"


def database_url() -> str:
    # Read on every call so tests can point DATABASE_URL at the test database.
    return os.environ.get("DATABASE_URL", DEFAULT_DATABASE_URL)


def connect() -> psycopg.Connection:
    # autocommit: each statement commits on its own; writes that must succeed together use conn.transaction().
    return psycopg.connect(database_url(), autocommit=True, row_factory=dict_row)


def get_conn():
    """FastAPI dependency: one connection per request, always closed."""
    conn = connect()
    try:
        yield conn
    finally:
        conn.close()


def init_db() -> None:
    """Apply schema.sql and load the seed into an empty database (both idempotent)."""
    with connect() as conn:
        conn.execute(SCHEMA_PATH.read_text())
        with conn.transaction():  # the seed is loaded completely or not at all
            seed_if_empty(conn)


def seed_if_empty(conn: psycopg.Connection) -> None:
    """Load branches, fridges, loggers and assignments from seed.json, only into an empty database."""
    if conn.execute("SELECT count(*) AS n FROM branches").fetchone()["n"] > 0:
        return

    seed = json.loads(SEED_PATH.read_text())

    fridge_ids = {}  # (branch name, fridge name) -> fridge id
    for branch in seed["branches"]:
        branch_id = conn.execute(
            "INSERT INTO branches (name) VALUES (%s) RETURNING id", (branch["name"],)
        ).fetchone()["id"]
        for fridge_name in branch["fridges"]:
            fridge_ids[(branch["name"], fridge_name)] = conn.execute(
                "INSERT INTO fridges (branch_id, name) VALUES (%s, %s) RETURNING id", (branch_id, fridge_name)
            ).fetchone()["id"]

    for logger in seed["loggers"]:
        conn.execute(
            "INSERT INTO loggers (id, unit, date_order) VALUES (%s, %s, %s)",
            (logger["id"], logger["unit"], logger["date_order"]),
        )

    for a in seed["assignments"]:
        conn.execute(
            "INSERT INTO logger_assignments (logger_id, fridge_id, start_date, end_date)"
            " VALUES (%s, %s, %s, %s)",
            (a["logger"], fridge_ids[(a["branch"], a["fridge"])], a["start_date"], a["end_date"]),
        )
