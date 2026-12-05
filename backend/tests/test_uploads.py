from datetime import datetime

from app import db

CLEAN_CSV = b"time,temperature\n2026-09-14 06:00,3.8\n2026-09-14 06:15,3.9\n2026-09-14 06:30,4.0\n"


def upload(client, *files):
    """POST (filename, bytes) pairs to /api/uploads and return the per-file results."""
    response = client.post(
        "/api/uploads", files=[("files", (name, content, "text/csv")) for name, content in files]
    )
    assert response.status_code == 200
    return response.json()


def stored_readings(logger_id):
    with db.connect() as conn:
        rows = conn.execute(
            "SELECT ts, temp_c FROM readings WHERE logger_id = %s ORDER BY ts", (logger_id,)
        ).fetchall()
    return [(r["ts"], r["temp_c"]) for r in rows]


def test_clean_file_is_stored(client):
    [result] = upload(client, ("TL-0512_2026-09-14.csv", CLEAN_CSV))

    assert result == {
        "filename": "TL-0512_2026-09-14.csv",
        "ok": True,
        "logger_id": "TL-0512",
        "rows_read": 3,
        "rows_added": 3,
        "error_readings": 0,
    }
    assert stored_readings("TL-0512") == [
        (datetime(2026, 9, 14, 6, 0), 3.8),
        (datetime(2026, 9, 14, 6, 15), 3.9),
        (datetime(2026, 9, 14, 6, 30), 4.0),
    ]


def test_uploading_the_same_file_twice_adds_nothing(client):
    upload(client, ("TL-0512_2026-09-14.csv", CLEAN_CSV))
    [second] = upload(client, ("TL-0512_2026-09-14.csv", CLEAN_CSV))

    assert second["rows_read"] == 3
    assert second["rows_added"] == 0
    assert len(stored_readings("TL-0512")) == 3


def test_file_name_without_logger_id_is_a_readable_error(client):
    [result] = upload(client, ("jerusalem week 38.csv", CLEAN_CSV))

    assert result["ok"] is False
    assert "logger number" in result["error"]


def test_unknown_logger_is_a_readable_error(client):
    [result] = upload(client, ("TL-9999.csv", CLEAN_CSV))

    assert result["ok"] is False
    assert "TL-9999 isn't set up" in result["error"]


def test_haifa_fahrenheit_day_month_file_is_stored_in_celsius(client):
    haifa = b"time,temperature\n14/09/2026 06:00,38.3\n14/09/2026 06:15,39.0\n01/10/2026 06:30,37.4\n"

    [result] = upload(client, ("TL-0231_2026-09-14.csv", haifa))

    assert result["ok"] is True
    assert stored_readings("TL-0231") == [
        (datetime(2026, 9, 14, 6, 0), 3.5),  # 38.3 °F
        (datetime(2026, 9, 14, 6, 15), 3.9),  # 39.0 °F
        (datetime(2026, 10, 1, 6, 30), 3.0),  # 37.4 °F; 01/10 is 1 October, not 10 January
    ]


def test_rounding_fahrenheit_never_moves_a_reading_across_5c(client):
    edge = b"time,temperature\n14/09/2026 06:00,41.0\n14/09/2026 06:15,41.1\n14/09/2026 06:30,40.9\n"

    upload(client, ("TL-0231.csv", edge))

    assert [temp for _, temp in stored_readings("TL-0231")] == [5.0, 5.1, 4.9]


def test_fahrenheit_values_for_a_celsius_logger_are_refused_and_name_the_logger(client):
    fahrenheit = b"time,temperature\n2026-09-14 06:00,38.3\n2026-09-14 06:15,39.0\n"

    [result] = upload(client, ("TL-0512.csv", fahrenheit))

    assert result["ok"] is False
    assert "TL-0512 is set to °C" in result["error"]
    assert "39.0" in result["error"]
    assert stored_readings("TL-0512") == []


def test_celsius_values_for_a_fahrenheit_logger_are_refused(client):
    celsius = b"time,temperature\n14/09/2026 06:00,3.8\n14/09/2026 06:15,3.9\n"

    [result] = upload(client, ("TL-0231.csv", celsius))

    assert result["ok"] is False
    assert "TL-0231 is set to °F" in result["error"]
    assert stored_readings("TL-0231") == []


def test_iso_dates_for_a_day_month_logger_are_refused_with_an_example(client):
    iso = b"time,temperature\n2026-09-14 06:00,38.3\n"

    [result] = upload(client, ("TL-0231.csv", iso))

    assert result["ok"] is False
    assert "Line 2" in result["error"]
    assert "14/09/2026 06:00" in result["error"]


def test_bad_row_rejects_the_whole_file_and_says_which_line(client):
    bad = b"time,temperature\n2026-09-14 06:00,3.8\n2026-09-14 06:15,n/a\n"

    [result] = upload(client, ("TL-0512.csv", bad))

    assert result["ok"] is False
    assert "Line 3" in result["error"]
    assert "n/a" in result["error"]
    assert stored_readings("TL-0512") == []


def test_err_is_stored_as_an_error_reading_and_counted(client):
    haifa = b"time,temperature\n14/09/2026 06:15,38.3\n14/09/2026 06:30,ERR\n14/09/2026 06:45, err \n14/09/2026 07:00,39.0\n"

    [result] = upload(client, ("TL-0231.csv", haifa))

    assert result["ok"] is True
    assert result["rows_read"] == 4
    assert result["rows_added"] == 4
    assert result["error_readings"] == 2
    # Not dropped and not a temperature: stored with no value (any letter case).
    assert stored_readings("TL-0231") == [
        (datetime(2026, 9, 14, 6, 15), 3.5),
        (datetime(2026, 9, 14, 6, 30), None),
        (datetime(2026, 9, 14, 6, 45), None),
        (datetime(2026, 9, 14, 7, 0), 3.9),
    ]


def test_a_file_of_only_err_readings_is_stored(client):
    [result] = upload(client, ("TL-0512.csv", b"time,temperature\n2026-09-14 06:00,ERR\n2026-09-14 06:15,ERR\n"))

    assert result["ok"] is True
    assert result["error_readings"] == 2
    assert stored_readings("TL-0512") == [(datetime(2026, 9, 14, 6, 0), None), (datetime(2026, 9, 14, 6, 15), None)]


def test_one_bad_file_does_not_stop_the_others(client):
    results = upload(client, ("no-id.csv", CLEAN_CSV), ("TL-0388.csv", CLEAN_CSV))

    assert [r["ok"] for r in results] == [False, True]
    assert len(stored_readings("TL-0388")) == 3
