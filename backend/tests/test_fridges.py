from app import db
from conftest import fridge_id, upload_file


def table_counts():
    with db.connect() as conn:
        return {
            table: conn.execute(f"SELECT count(*) AS n FROM {table}").fetchone()["n"]
            for table in ("branches", "fridges", "loggers", "logger_assignments")
        }


def test_seed_loads_once(client):
    first = table_counts()
    db.init_db()  # what a restart does
    second = table_counts()

    assert first == {"branches": 4, "fridges": 5, "loggers": 4, "logger_assignments": 0}  # assignments come from uploads
    assert second == first


def test_fridges_are_grouped_by_branch(client):
    branches = client.get("/api/fridges").json()

    assert [(b["name"], [f["name"] for f in b["fridges"]]) for b in branches] == [
        ("Haifa", ["Dairy"]),
        ("Jerusalem", ["Dairy"]),
        ("Rishon LeZion", ["Cream cakes"]),
        ("Tel Aviv", ["Display 2", "Walk-in"]),
    ]


def test_current_logger_follows_dated_assignment(client):
    week = b"time,temperature\n2026-09-16 10:00,3.9\n2026-09-17 10:00,4.0\n"
    upload_file(client, "TL-0417.csv", week)  # in the Walk-in
    upload_file(client, "TL-0417.csv", week, fridge_id=fridge_id(client, "Tel Aviv", "Display 2"), since="2026-09-17")
    upload_file(client, "TL-0231.csv", b"time,temperature\n16/09/2026 10:00,38.5\n")

    branches = client.get("/api/fridges").json()
    current = {(b["name"], f["name"]): f["current_logger"] for b in branches for f in b["fridges"]}

    # TL-0417 moved from the Walk-in to Display 2 on 2026-09-17, so today it is in Display 2
    # and the Walk-in has no logger.
    assert current[("Tel Aviv", "Display 2")] == "TL-0417"
    assert current[("Tel Aviv", "Walk-in")] is None
    assert current[("Haifa", "Dairy")] == "TL-0231"
