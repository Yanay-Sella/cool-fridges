from conftest import fridge_id, upload_file


def upload(client, filename, content):
    assert upload_file(client, filename, content)["ok"]


def get_readings(client, fridge, **params):
    response = client.get(f"/api/fridges/{fridge}/readings", params=params)
    assert response.status_code == 200
    return response.json()


# TL-0417 moved from the Walk-in to Display 2 on 2026-09-17.
TL_0417_CSV = (
    b"time,temperature\n"
    b"2026-09-16 23:30,4.0\n"
    b"2026-09-16 23:45,4.1\n"
    b"2026-09-17 00:00,4.2\n"
    b"2026-09-17 00:15,4.3\n"
)


def record_tl_0417_move(client, content):
    """Upload a file in the Walk-in, then again with the move to Display 2 on 17 Sep (its first file spans the move)."""
    upload(client, "TL-0417.csv", content)
    assert upload_file(client, "TL-0417.csv", content, fridge_id=fridge_id(client, "Tel Aviv", "Display 2"), since="2026-09-17")["ok"]


def test_readings_follow_the_logger_move(client):
    record_tl_0417_move(client, TL_0417_CSV)
    walk_in = get_readings(client, fridge_id(client, "Tel Aviv", "Walk-in"), **{"from": "2026-09-16", "to": "2026-09-17"})
    display_2 = get_readings(client, fridge_id(client, "Tel Aviv", "Display 2"), **{"from": "2026-09-16", "to": "2026-09-17"})

    assert [r["ts"] for r in walk_in["readings"]] == ["2026-09-16T23:30:00", "2026-09-16T23:45:00"]
    assert [r["ts"] for r in display_2["readings"]] == ["2026-09-17T00:00:00", "2026-09-17T00:15:00"]
    assert {r["logger_id"] for r in display_2["readings"]} == {"TL-0417"}


def test_readings_are_sorted_and_limited_to_the_range(client):
    out_of_order = (
        b"time,temperature\n"
        b"2026-09-15 08:00,4.5\n"
        b"2026-09-14 23:45,3.9\n"  # last reading of the day before the range
        b"2026-09-15 00:00,4.0\n"
        b"2026-09-16 00:00,4.6\n"  # first reading of the day after the range
        b"2026-09-15 23:45,4.4\n"
    )
    upload(client, "TL-0512.csv", out_of_order)

    body = get_readings(client, fridge_id(client, "Jerusalem", "Dairy"), **{"from": "2026-09-15", "to": "2026-09-15"})

    assert body["fridge"]["branch"] == "Jerusalem"
    assert [(r["ts"], r["temp_c"]) for r in body["readings"]] == [
        ("2026-09-15T00:00:00", 4.0),
        ("2026-09-15T08:00:00", 4.5),
        ("2026-09-15T23:45:00", 4.4),
    ]


def test_default_range_is_the_last_week_with_data(client):
    upload(client, "TL-0512.csv", b"time,temperature\n2026-09-01 12:00,4.0\n2026-09-10 12:00,4.1\n2026-09-20 12:00,4.2\n")

    body = get_readings(client, fridge_id(client, "Jerusalem", "Dairy"))

    assert (body["from"], body["to"]) == ("2026-09-14", "2026-09-20")
    assert [r["ts"] for r in body["readings"]] == ["2026-09-20T12:00:00"]


def test_fridge_without_readings_returns_an_empty_list(client):
    body = get_readings(client, fridge_id(client, "Rishon LeZion", "Cream cakes"))

    assert body["readings"] == []


def test_bad_requests_get_a_clear_error(client):
    assert client.get("/api/fridges/9999/readings").status_code == 404

    response = client.get(
        f"/api/fridges/{fridge_id(client, 'Jerusalem', 'Dairy')}/readings", params={"from": "2026-09-20", "to": "2026-09-14"}
    )
    assert response.status_code == 400
    assert response.json()["detail"] == "The start date is after the end date."


WARM_UP_CSV = (
    b"time,temperature\n"
    b"2026-09-16 10:00,4.6\n"
    b"2026-09-16 10:15,5.4\n"
    b"2026-09-16 10:30,6.3\n"
    b"2026-09-16 10:45,7.1\n"
    b"2026-09-16 11:00,4.8\n"
)


def test_excursions_endpoint_lists_the_warm_up(client):
    upload(client, "TL-0388.csv", WARM_UP_CSV)

    response = client.get(f"/api/fridges/{fridge_id(client, 'Rishon LeZion', 'Cream cakes')}/excursions")

    assert response.status_code == 200
    body = response.json()
    assert (body["from"], body["to"], body["limit_c"]) == ("2026-09-10", "2026-09-16", 5.0)
    assert body["excursions"] == [
        {"start": "2026-09-16T10:15:00", "end": "2026-09-16T11:00:00", "duration_minutes": 45, "max_duration_minutes": 45, "max_temp": 7.1,
         "ended": True},
    ]


def test_brief_spike_is_listed_but_the_fridge_is_ok(client):
    upload(client, "TL-0388.csv", b"time,temperature\n2026-09-16 10:00,4.1\n2026-09-16 10:15,9.4\n2026-09-16 10:30,4.3\n")
    rishon = fridge_id(client, "Rishon LeZion", "Cream cakes")

    body = client.get(f"/api/fridges/{rishon}/excursions").json()
    [overview] = [f for f in client.get("/api/overview").json() if f["id"] == rishon]

    assert body["min_excursion_readings"] == 2
    assert body["excursions"] == []
    assert [(s["start"], s["max_temp"]) for s in body["brief_spikes"]] == [("2026-09-16T10:15:00", 9.4)]
    assert (overview["status"], overview["excursions"]) == ("ok", 0)


def test_overview_puts_problem_fridges_first(client):
    upload(client, "TL-0512.csv", b"time,temperature\n2026-09-16 10:00,3.9\n2026-09-16 10:15,4.0\n")
    upload(client, "TL-0388.csv", WARM_UP_CSV)

    fridges = client.get("/api/overview").json()

    assert [(f["branch"], f["name"], f["status"], f["excursions"]) for f in fridges] == [
        ("Rishon LeZion", "Cream cakes", "problem", 1),
        ("Jerusalem", "Dairy", "ok", 0),
        ("Haifa", "Dairy", "no_data", 0),
        ("Tel Aviv", "Display 2", "no_data", 0),
        ("Tel Aviv", "Walk-in", "no_data", 0),
    ]
    assert fridges[0]["last_reading"] == {"ts": "2026-09-16T11:00:00", "temp_c": 4.8}
    assert fridges[0]["current_logger"] == "TL-0388"
    assert fridges[2]["last_reading"] is None


def test_err_readings_reach_the_api_without_a_temperature(client):
    upload(client, "TL-0512.csv", b"time,temperature\n2026-09-16 10:00,3.9\n2026-09-16 10:15,ERR\n")
    jerusalem = fridge_id(client, "Jerusalem", "Dairy")

    readings = client.get(f"/api/fridges/{jerusalem}/readings").json()["readings"]
    [overview] = [f for f in client.get("/api/overview").json() if f["id"] == jerusalem]

    assert [(r["ts"], r["temp_c"]) for r in readings] == [("2026-09-16T10:00:00", 3.9), ("2026-09-16T10:15:00", None)]
    assert overview["status"] == "ok"
    assert overview["last_reading"] == {"ts": "2026-09-16T10:15:00", "temp_c": None}


def test_readings_endpoint_returns_the_gaps(client):
    upload(client, "TL-0512.csv", b"time,temperature\n2026-09-14 06:00,3.8\n2026-09-14 06:15,3.9\n2026-09-14 08:30,4.0\n")

    body = get_readings(client, fridge_id(client, "Jerusalem", "Dairy"))

    assert body["gap_limit_minutes"] == 30
    assert body["gaps"] == [{"start": "2026-09-14T06:15:00", "end": "2026-09-14T08:30:00", "minutes": 135}]


def overview_by_name(client):
    return {(f["branch"], f["name"]): f for f in client.get("/api/overview").json()}


def test_a_fridge_more_than_a_day_behind_the_newest_data_is_stale(client):
    upload(client, "TL-0388.csv", b"time,temperature\n2026-09-18 10:00,3.9\n")  # the newest data in the app
    upload(client, "TL-0512.csv", b"time,temperature\n2026-09-17 10:00,3.9\n")  # exactly 1 day behind
    upload(client, "TL-0417.csv", b"time,temperature\n2026-09-17 09:45,3.9\n")  # 1 day and 15 minutes behind

    fridges = overview_by_name(client)

    assert fridges[("Rishon LeZion", "Cream cakes")]["missing_data"] == []
    assert fridges[("Jerusalem", "Dairy")]["missing_data"] == []
    assert fridges[("Tel Aviv", "Walk-in")]["missing_data"] == ["stale"]
    assert fridges[("Tel Aviv", "Walk-in")]["last_good_reading_ts"] == "2026-09-17T09:45:00"


def test_no_logger_and_no_readings_are_missing_data(client):
    # Before any upload, no fridge has a logger: only uploads put loggers in fridges.
    assert {tuple(f["missing_data"]) for f in client.get("/api/overview").json()} == {("no_readings", "no_logger")}

    record_tl_0417_move(client, TL_0417_CSV)
    fridges = overview_by_name(client)

    # TL-0417 left the Walk-in on 17 Sep and nothing replaced it.
    assert fridges[("Tel Aviv", "Walk-in")]["missing_data"] == ["no_logger"]
    assert fridges[("Tel Aviv", "Display 2")]["missing_data"] == []
    assert fridges[("Haifa", "Dairy")]["missing_data"] == ["no_readings", "no_logger"]


def test_a_fridge_can_be_above_5c_and_stale_at_once(client):
    upload(client, "TL-0388.csv", WARM_UP_CSV)  # ends 16 Sep 11:00
    upload(client, "TL-0512.csv", b"time,temperature\n2026-09-18 10:00,3.9\n")

    rishon = overview_by_name(client)[("Rishon LeZion", "Cream cakes")]

    assert (rishon["status"], rishon["missing_data"]) == ("problem", ["stale"])


def test_only_err_readings_are_not_ok_and_count_as_missing_data(client):
    upload(client, "TL-0512.csv", b"time,temperature\n2026-09-16 10:00,ERR\n2026-09-16 10:15,ERR\n")

    jerusalem = overview_by_name(client)[("Jerusalem", "Dairy")]

    assert jerusalem["status"] == "no_data"
    assert jerusalem["missing_data"] == ["stale"]
    assert jerusalem["last_good_reading_ts"] is None
    assert jerusalem["last_reading"] == {"ts": "2026-09-16T10:15:00", "temp_c": None}
