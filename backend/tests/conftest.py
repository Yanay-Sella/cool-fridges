import re

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg.conninfo import make_conninfo

from app import db
from app.main import app

TEST_DB_NAME = "cool_fridges_test"


@pytest.fixture(scope="session")
def test_database_url():
    """URL of a separate test database on the same server, created once if missing."""
    with psycopg.connect(db.database_url(), autocommit=True) as conn:
        exists = conn.execute("SELECT 1 FROM pg_database WHERE datname = %s", (TEST_DB_NAME,)).fetchone()
        if not exists:
            conn.execute(f"CREATE DATABASE {TEST_DB_NAME}")
    return make_conninfo(db.database_url(), dbname=TEST_DB_NAME)


@pytest.fixture
def client(test_database_url, monkeypatch):
    """A test client on an emptied, freshly seeded test database."""
    monkeypatch.setenv("DATABASE_URL", test_database_url)
    with psycopg.connect(test_database_url, autocommit=True) as conn:
        conn.execute("DROP SCHEMA public CASCADE; CREATE SCHEMA public")
    with TestClient(app) as client:  # the context manager runs the startup hook (schema + seed)
        yield client


# Where each seeded logger is in Summer's email, picked in the form when it has no fridge yet.
HOME_FRIDGES = {
    "TL-0231": ("Haifa", "Dairy"),
    "TL-0388": ("Rishon LeZion", "Cream cakes"),
    "TL-0417": ("Tel Aviv", "Walk-in"),
    "TL-0512": ("Jerusalem", "Dairy"),
}


def fridge_id(client, branch_name, fridge_name):
    branches = client.get("/api/fridges").json()
    [fridge] = [f for b in branches if b["name"] == branch_name for f in b["fridges"] if f["name"] == fridge_name]
    return fridge["id"]


def upload_file(client, filename, content, **form):
    """POST one file as the Upload page does; by default the logger ID from its name, in its latest (or home) fridge."""
    if "logger_id" not in form:
        form["logger_id"] = re.search(r"TL-\d{4}", filename).group()
    if "fridge_id" not in form:
        [logger] = [logger for logger in client.get("/api/loggers").json() if logger["id"] == form["logger_id"]]
        form["fridge_id"] = logger["fridge_id"] or fridge_id(client, *HOME_FRIDGES[form["logger_id"]])
    response = client.post("/api/uploads", files={"file": (filename, content, "text/csv")}, data=form)
    assert response.status_code == 200
    return response.json()
