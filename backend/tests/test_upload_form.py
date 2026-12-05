# The upload form: the logger ID, its fridge (recording moves) and a new logger's settings.
from app import db
from conftest import upload_file

TWO_DAYS = b"time,temperature\n2026-09-17 10:00,3.9\n2026-09-17 10:15,4.0\n2026-09-18 10:00,4.1\n"


def fridge_id(client, branch_name, fridge_name):
    branches = client.get("/api/fridges").json()
    [fridge] = [f for b in branches if b["name"] == branch_name for f in b["fridges"] if f["name"] == fridge_name]
    return fridge["id"]


def readings_by_logger(client, fridge):
    """{ts: logger_id} of a fridge's readings on 17–18 Sep."""
    response = client.get(f"/api/fridges/{fridge}/readings", params={"from": "2026-09-17", "to": "2026-09-18"})
    return {r["ts"]: r["logger_id"] for r in response.json()["readings"]}


def assignments(logger_id):
    with db.connect() as conn:
        rows = conn.execute(
            "SELECT f.name AS fridge, a.start_date::text AS start, a.end_date::text AS end"
            " FROM logger_assignments a JOIN fridges f ON f.id = a.fridge_id"
            " WHERE a.logger_id = %s ORDER BY a.start_date",
            (logger_id,),
        ).fetchall()
    return [(r["fridge"], r["start"], r["end"]) for r in rows]


def test_a_file_named_without_a_logger_id_uploads_with_the_id_from_the_form(client):
    result = upload_file(
        client, "jerusalem week 38.csv", TWO_DAYS, logger_id=" tl-0512 ", fridge_id=fridge_id(client, "Jerusalem", "Dairy")
    )

    assert (result["ok"], result["logger_id"], result["rows_added"]) == (True, "TL-0512", 3)


def test_the_same_fridge_leaves_the_assignments_alone(client):
    before = assignments("TL-0417")

    result = upload_file(client, "TL-0417.csv", TWO_DAYS)  # its latest fridge, Display 2, as the form preselects

    assert (result["ok"], result["fridge"], result["moved_since"]) == (True, "Display 2", None)
    assert assignments("TL-0417") == before


def test_a_move_splits_the_readings_between_the_two_fridges(client):
    walk_in = fridge_id(client, "Tel Aviv", "Walk-in")  # empty since TL-0417 left it on 17 Sep

    result = upload_file(client, "TL-0512.csv", TWO_DAYS, fridge_id=walk_in, since="2026-09-18")

    assert (result["ok"], result["moved_since"], result["unassigned_readings"]) == (True, "2026-09-18", 0)
    assert assignments("TL-0512") == [("Dairy", "2026-01-01", "2026-09-18"), ("Walk-in", "2026-09-18", None)]
    assert readings_by_logger(client, fridge_id(client, "Jerusalem", "Dairy")) == {
        "2026-09-17T10:00:00": "TL-0512",
        "2026-09-17T10:15:00": "TL-0512",
    }
    assert readings_by_logger(client, walk_in) == {"2026-09-18T10:00:00": "TL-0512"}


def test_a_move_without_a_date_counts_from_the_first_day_in_the_file(client):
    result = upload_file(client, "TL-0512.csv", TWO_DAYS, fridge_id=fridge_id(client, "Tel Aviv", "Walk-in"))

    assert result["moved_since"] == "2026-09-17"
    assert assignments("TL-0512")[-1] == ("Walk-in", "2026-09-17", None)


def test_a_move_dated_before_the_current_fridge_is_refused_and_changes_nothing(client):
    before = assignments("TL-0417")

    result = upload_file(
        client, "TL-0417.csv", TWO_DAYS, fridge_id=fridge_id(client, "Tel Aviv", "Walk-in"), since="2026-09-17"
    )

    assert result["ok"] is False
    assert "TL-0417 has been in Display 2 · Tel Aviv since 17 Sep 2026" in result["error"]
    assert assignments("TL-0417") == before
    assert readings_by_logger(client, fridge_id(client, "Tel Aviv", "Display 2")) == {}


def test_a_refused_file_does_not_move_the_logger(client):
    before = assignments("TL-0512")

    result = upload_file(client, "TL-0512.csv", b"time,Temp\n2026-09-17 10:00,3.9\n", fridge_id=fridge_id(client, "Tel Aviv", "Walk-in"))

    assert result["ok"] is False
    assert assignments("TL-0512") == before


def test_a_new_logger_is_set_up_from_the_form(client):
    walk_in = fridge_id(client, "Tel Aviv", "Walk-in")

    result = upload_file(client, "TL-0600.csv", TWO_DAYS, fridge_id=walk_in, unit="C", date_order="YMD")

    assert (result["ok"], result["new_logger"], result["moved_since"]) == (True, True, "2026-09-17")
    assert assignments("TL-0600") == [("Walk-in", "2026-09-17", None)]
    [logger] = [logger for logger in client.get("/api/loggers").json() if logger["id"] == "TL-0600"]
    assert (logger["unit"], logger["date_order"], logger["fridge"], logger["branch"]) == ("C", "YMD", "Walk-in", "Tel Aviv")
    assert set(readings_by_logger(client, walk_in).values()) == {"TL-0600"}


def test_a_new_logger_without_its_unit_is_refused(client):
    result = upload_file(client, "TL-0600.csv", TWO_DAYS, fridge_id=fridge_id(client, "Tel Aviv", "Walk-in"))

    assert result["ok"] is False
    assert "TL-0600 is a new logger: choose its unit" in result["error"]
    assert assignments("TL-0600") == []
    assert all(logger["id"] != "TL-0600" for logger in client.get("/api/loggers").json())


def test_a_logger_put_in_a_fridge_replaces_the_one_that_was_there(client):
    dairy = fridge_id(client, "Jerusalem", "Dairy")
    upload_file(client, "TL-0512.csv", TWO_DAYS)

    result = upload_file(client, "TL-0600.csv", TWO_DAYS, fridge_id=dairy, since="2026-09-18", unit="C", date_order="YMD")

    assert (result["ok"], result["replaced_logger"]) == (True, "TL-0512")
    assert assignments("TL-0512") == [("Dairy", "2026-01-01", "2026-09-18")]
    assert readings_by_logger(client, dairy) == {
        "2026-09-17T10:00:00": "TL-0512",
        "2026-09-17T10:15:00": "TL-0512",
        "2026-09-18T10:00:00": "TL-0600",
    }


def test_readings_before_the_logger_was_in_any_fridge_are_counted(client):
    result = upload_file(
        client, "TL-0600.csv", TWO_DAYS,
        fridge_id=fridge_id(client, "Tel Aviv", "Walk-in"), since="2026-09-18", unit="C", date_order="YMD",
    )

    assert (result["ok"], result["rows_added"], result["unassigned_readings"]) == (True, 3, 2)
