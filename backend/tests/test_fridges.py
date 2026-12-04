from app import db


def table_counts():
    conn = db.connect()
    try:
        return {
            table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in ("branches", "fridges", "loggers", "logger_assignments")
        }
    finally:
        conn.close()


def test_seed_loads_once(client):
    first = table_counts()
    db.init_db()  # what a restart does
    second = table_counts()

    assert first == {"branches": 4, "fridges": 5, "loggers": 4, "logger_assignments": 5}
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
    branches = client.get("/api/fridges").json()
    current = {(b["name"], f["name"]): f["current_logger"] for b in branches for f in b["fridges"]}

    # TL-0417 moved from the Walk-in to Display 2 on 2026-09-17, so today it is in Display 2
    # and the Walk-in has no logger.
    assert current[("Tel Aviv", "Display 2")] == "TL-0417"
    assert current[("Tel Aviv", "Walk-in")] is None
    assert current[("Haifa", "Dairy")] == "TL-0231"
