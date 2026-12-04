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


def test_fahrenheit_logger_is_refused_until_supported(client):
    [result] = upload(client, ("TL-0231.csv", CLEAN_CSV))

    assert result["ok"] is False
    assert stored_readings("TL-0231") == []


def test_bad_row_rejects_the_whole_file_and_says_which_line(client):
    bad = b"time,temperature\n2026-09-14 06:00,3.8\n2026-09-14 06:15,ERR\n"

    [result] = upload(client, ("TL-0512.csv", bad))

    assert result["ok"] is False
    assert "Line 3" in result["error"]
    assert stored_readings("TL-0512") == []


def test_one_bad_file_does_not_stop_the_others(client):
    results = upload(client, ("no-id.csv", CLEAN_CSV), ("TL-0388.csv", CLEAN_CSV))

    assert [r["ok"] for r in results] == [False, True]
    assert len(stored_readings("TL-0388")) == 3
