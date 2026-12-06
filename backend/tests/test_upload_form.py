# The upload form: the logger ID, its fridge (recording moves, in any upload order) and a new logger's settings.
import pytest

from app import db
from conftest import fridge_id, upload_file

TWO_DAYS = b"time,temperature\n2026-09-17 10:00,3.9\n2026-09-17 10:15,4.0\n2026-09-18 10:00,4.1\n"
DAY_BEFORE = b"time,temperature\n2026-09-16 10:00,3.8\n"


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
    upload_file(client, "TL-0417.csv", DAY_BEFORE)  # in the Walk-in from 16 Sep
    before = assignments("TL-0417")

    result = upload_file(client, "TL-0417.csv", TWO_DAYS)  # its latest fridge, as the form preselects

    assert (result["ok"], result["fridge"], result["moved_since"]) == (True, "Walk-in", None)
    assert assignments("TL-0417") == before == [("Walk-in", "2026-09-16", None)]


def test_a_move_splits_the_readings_between_the_two_fridges(client):
    walk_in = fridge_id(client, "Tel Aviv", "Walk-in")
    upload_file(client, "TL-0512.csv", DAY_BEFORE)  # in its Dairy from 16 Sep

    result = upload_file(client, "TL-0512.csv", TWO_DAYS, fridge_id=walk_in, since="2026-09-18")

    assert (result["ok"], result["moved_since"], result["unassigned_readings"]) == (True, "2026-09-18", 0)
    assert result["placements"] == [
        {"fridge": "Dairy", "branch": "Jerusalem", "from": "2026-09-17", "to": "2026-09-17"},
        {"fridge": "Walk-in", "branch": "Tel Aviv", "from": "2026-09-18", "to": "2026-09-18"},
    ]
    assert assignments("TL-0512") == [("Dairy", "2026-09-16", "2026-09-18"), ("Walk-in", "2026-09-18", None)]
    assert readings_by_logger(client, fridge_id(client, "Jerusalem", "Dairy")) == {
        "2026-09-17T10:00:00": "TL-0512",
        "2026-09-17T10:15:00": "TL-0512",
    }
    assert readings_by_logger(client, walk_in) == {"2026-09-18T10:00:00": "TL-0512"}


def test_a_move_without_a_date_counts_from_the_first_day_in_the_file(client):
    upload_file(client, "TL-0512.csv", DAY_BEFORE)

    result = upload_file(client, "TL-0512.csv", TWO_DAYS, fridge_id=fridge_id(client, "Tel Aviv", "Walk-in"))

    assert result["moved_since"] == "2026-09-17"
    assert assignments("TL-0512") == [("Dairy", "2026-09-16", "2026-09-17"), ("Walk-in", "2026-09-17", None)]


WEEK_BEFORE_MOVE = b"time,temperature\n2026-09-07 10:00,3.8\n2026-09-13 10:00,3.9\n"
WEEK_OF_MOVE = b"time,temperature\n2026-09-14 10:00,4.0\n2026-09-16 10:00,4.1\n2026-09-17 10:00,4.2\n"


@pytest.mark.parametrize("order", ["by date", "newest file first"])
def test_files_can_be_uploaded_in_any_order(client, order):
    walk_in = ("TL-0417_2026-09-07.csv", WEEK_BEFORE_MOVE, {"fridge_id": fridge_id(client, "Tel Aviv", "Walk-in")})
    move = ("TL-0417_2026-09-14.csv", WEEK_OF_MOVE, {"fridge_id": fridge_id(client, "Tel Aviv", "Display 2"), "since": "2026-09-17"})
    uploads = [walk_in, move] if order == "by date" else [move, walk_in]

    for filename, content, form in uploads:
        assert upload_file(client, filename, content, **form)["ok"]

    assert assignments("TL-0417") == [("Walk-in", "2026-09-07", "2026-09-17"), ("Display 2", "2026-09-17", None)]
    assert readings_by_logger(client, fridge_id(client, "Tel Aviv", "Display 2")) == {"2026-09-17T10:00:00": "TL-0417"}
    walk_in_days = client.get(
        f"/api/fridges/{fridge_id(client, 'Tel Aviv', 'Walk-in')}/readings", params={"from": "2026-09-07", "to": "2026-09-20"}
    ).json()["readings"]
    assert [r["ts"][:10] for r in walk_in_days] == ["2026-09-07", "2026-09-13", "2026-09-14", "2026-09-16"]


def test_uploading_again_with_another_fridge_corrects_a_wrong_pick(client):
    upload_file(client, "TL-0512.csv", DAY_BEFORE)  # Dairy from 16 Sep
    upload_file(client, "TL-0512.csv", TWO_DAYS, fridge_id=fridge_id(client, "Tel Aviv", "Walk-in"))  # wrong: from 17 Sep

    result = upload_file(client, "TL-0512.csv", TWO_DAYS, fridge_id=fridge_id(client, "Jerusalem", "Dairy"))

    assert (result["ok"], result["moved_since"], result["rows_added"]) == (True, "2026-09-17", 0)
    assert assignments("TL-0512") == [("Dairy", "2026-09-16", None)]  # the two Dairy stays are one again
    assert readings_by_logger(client, fridge_id(client, "Tel Aviv", "Walk-in")) == {}


def test_a_refused_file_does_not_move_the_logger(client):
    upload_file(client, "TL-0512.csv", DAY_BEFORE)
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


@pytest.mark.parametrize("order", ["by date", "newest file first"])
def test_a_logger_put_in_a_fridge_replaces_the_one_that_was_there(client, order):
    dairy = fridge_id(client, "Jerusalem", "Dairy")
    old = ("TL-0512.csv", TWO_DAYS, {})  # in the Dairy from 17 Sep
    new = ("TL-0600.csv", TWO_DAYS, {"fridge_id": dairy, "since": "2026-09-18", "unit": "C", "date_order": "YMD"})

    results = [upload_file(client, f, c, **form) for f, c, form in ([old, new] if order == "by date" else [new, old])]

    assert all(r["ok"] for r in results)
    if order == "by date":
        assert results[1]["replaced_logger"] == "TL-0512"
    assert assignments("TL-0512") == [("Dairy", "2026-09-17", "2026-09-18")]
    assert assignments("TL-0600") == [("Dairy", "2026-09-18", None)]
    assert readings_by_logger(client, dairy) == {
        "2026-09-17T10:00:00": "TL-0512",
        "2026-09-17T10:15:00": "TL-0512",
        "2026-09-18T10:00:00": "TL-0600",
    }


def test_two_loggers_going_into_one_fridge_on_the_same_day_is_refused(client):
    dairy = fridge_id(client, "Jerusalem", "Dairy")
    upload_file(client, "TL-0512.csv", TWO_DAYS)  # in the Dairy from 17 Sep

    result = upload_file(client, "TL-0600.csv", TWO_DAYS, fridge_id=dairy, unit="C", date_order="YMD")

    assert result["ok"] is False
    assert "Logger TL-0512 went into Dairy on 17 Sep 2026 too" in result["error"]
    assert assignments("TL-0600") == []
    assert all(logger["id"] != "TL-0600" for logger in client.get("/api/loggers").json())


def test_readings_before_the_logger_was_in_any_fridge_are_counted(client):
    result = upload_file(
        client, "TL-0600.csv", TWO_DAYS,
        fridge_id=fridge_id(client, "Tel Aviv", "Walk-in"), since="2026-09-18", unit="C", date_order="YMD",
    )

    assert (result["ok"], result["rows_added"], result["unassigned_readings"]) == (True, 3, 2)
