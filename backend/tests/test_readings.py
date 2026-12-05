def upload(client, filename, content):
    response = client.post("/api/uploads", files=[("files", (filename, content, "text/csv"))])
    assert response.json()[0]["ok"]


def fridge_id(client, branch_name, fridge_name):
    branches = client.get("/api/fridges").json()
    [fridge] = [f for b in branches if b["name"] == branch_name for f in b["fridges"] if f["name"] == fridge_name]
    return fridge["id"]


def get_readings(client, fridge, **params):
    response = client.get(f"/api/fridges/{fridge}/readings", params=params)
    assert response.status_code == 200
    return response.json()


# TL-0417 moved from the Walk-in to Display 2 on 2026-09-17 (see seed.json).
TL_0417_CSV = (
    b"time,temperature\n"
    b"2026-09-16 23:30,4.0\n"
    b"2026-09-16 23:45,4.1\n"
    b"2026-09-17 00:00,4.2\n"
    b"2026-09-17 00:15,4.3\n"
)


def test_readings_follow_the_logger_move(client):
    upload(client, "TL-0417.csv", TL_0417_CSV)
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
