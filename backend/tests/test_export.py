import io
from datetime import datetime

from openpyxl import load_workbook

RISHON_CSV = (
    b"time,temperature\n"
    b"2026-09-15 23:45,4.0\n"  # the day before the exported period
    b"2026-09-16 10:00,4.6\n"
    b"2026-09-16 10:15,5.4\n"
    b"2026-09-16 10:30,6.3\n"
    b"2026-09-16 10:45,4.8\n"
    b"2026-09-17 09:00,5.6\n"  # still above at the last reading of the period
)


def branch_id(client, name):
    [branch] = [b for b in client.get("/api/fridges").json() if b["name"] == name]
    return branch["id"]


def export(client, branch, **params):
    response = client.get(f"/api/branches/{branch}/export.xlsx", params=params)
    assert response.status_code == 200
    return response, load_workbook(io.BytesIO(response.content))


def data_rows(sheet, header_row):
    return [list(row) for row in sheet.iter_rows(min_row=header_row + 1, values_only=True)]


def test_branch_export_has_summary_times_and_readings(client):
    client.post("/api/uploads", files=[("files", ("TL-0388.csv", RISHON_CSV, "text/csv"))])

    response, workbook = export(client, branch_id(client, "Rishon LeZion"), **{"from": "2026-09-16", "to": "2026-09-17"})

    assert response.headers["content-type"].startswith("application/vnd.openxmlformats")
    assert "cool-fridges_Rishon-LeZion_2026-09-16_2026-09-17.xlsx" in response.headers["content-disposition"]
    assert workbook.sheetnames == ["Summary", "Times above 5 °C", "Readings"]

    summary = workbook["Summary"]
    assert summary["A1"].value == "Squanchy Bakery · Rishon LeZion · 16 Sep 2026 – 17 Sep 2026"
    assert summary["A6"].value == "Fridge"
    assert data_rows(summary, 6) == [
        ["Cream cakes", "TL-0388", 5, 0, 2, 30, 6.3, 0, datetime(2026, 9, 17, 9, 0), 5.6],
    ]

    assert data_rows(workbook["Times above 5 °C"], 1) == [
        ["Cream cakes", datetime(2026, 9, 16, 10, 15), datetime(2026, 9, 16, 10, 45), 30, None, 6.3, None],
        ["Cream cakes", datetime(2026, 9, 17, 9, 0), datetime(2026, 9, 17, 9, 0), 0, None, 5.6, "yes"],
    ]

    readings = data_rows(workbook["Readings"], 1)
    assert readings[0] == ["TL-0388", "Rishon LeZion", "Cream cakes", datetime(2026, 9, 16, 10, 0), 4.6]
    assert len(readings) == 5  # 15 Sep is outside the period


def test_branch_export_lists_every_fridge_even_without_readings(client):
    _, workbook = export(client, branch_id(client, "Tel Aviv"), **{"from": "2026-09-14", "to": "2026-09-20"})

    assert data_rows(workbook["Summary"], 6) == [
        ["Display 2", None, 0, 0, 0, 0, None, 0, None, None],
        ["Walk-in", None, 0, 0, 0, 0, None, 0, None, None],
    ]
    assert data_rows(workbook["Readings"], 1) == []


def test_branch_export_bad_requests(client):
    rishon = branch_id(client, "Rishon LeZion")
    assert client.get("/api/branches/9999/export.xlsx", params={"from": "2026-09-14", "to": "2026-09-20"}).status_code == 404
    assert client.get(f"/api/branches/{rishon}/export.xlsx").status_code == 422  # dates are required
    response = client.get(f"/api/branches/{rishon}/export.xlsx", params={"from": "2026-09-20", "to": "2026-09-14"})
    assert response.status_code == 400


# TL-0417 moved from the Walk-in to Display 2 on 2026-09-17 (see seed.json).
TL_0417_CSV = b"time,temperature\n2026-09-16 23:45,4.1\n2026-09-17 00:00,5.2\n2026-09-17 00:15,4.3\n"


def test_fridge_export_covers_only_that_fridge_and_period(client):
    client.post("/api/uploads", files=[("files", ("TL-0417.csv", TL_0417_CSV, "text/csv"))])
    [tel_aviv] = [b for b in client.get("/api/fridges").json() if b["name"] == "Tel Aviv"]
    [display_2] = [f for f in tel_aviv["fridges"] if f["name"] == "Display 2"]

    response = client.get(f"/api/fridges/{display_2['id']}/export.xlsx", params={"from": "2026-09-16", "to": "2026-09-17"})

    assert response.status_code == 200
    assert "cool-fridges_Tel-Aviv_Display-2_2026-09-16_2026-09-17.xlsx" in response.headers["content-disposition"]
    workbook = load_workbook(io.BytesIO(response.content))
    assert workbook["Summary"]["A1"].value == "Squanchy Bakery · Tel Aviv · Display 2 · 16 Sep 2026 – 17 Sep 2026"
    assert data_rows(workbook["Summary"], 6) == [
        # 5.2 is Display 2's first reading: nothing before it shows a rise, so it counts as a time above, not a spike.
        ["Display 2", "TL-0417", 2, 0, 1, 15, 5.2, 0, datetime(2026, 9, 17, 0, 15), 4.3],
    ]
    # The 16 Sep reading was taken in the Walk-in, so it isn't Display 2's.
    assert [row[3] for row in data_rows(workbook["Readings"], 1)] == [datetime(2026, 9, 17, 0, 0), datetime(2026, 9, 17, 0, 15)]


def test_fridge_export_bad_requests(client):
    assert client.get("/api/fridges/9999/export.xlsx", params={"from": "2026-09-14", "to": "2026-09-20"}).status_code == 404
    assert client.get("/api/fridges/1/export.xlsx").status_code == 422  # dates are required


def test_export_counts_brief_spikes_but_not_as_times_above(client):
    door = b"time,temperature\n2026-09-16 10:00,4.1\n2026-09-16 10:15,9.4\n2026-09-16 10:30,4.3\n"
    client.post("/api/uploads", files=[("files", ("TL-0388.csv", door, "text/csv"))])

    _, workbook = export(client, branch_id(client, "Rishon LeZion"), **{"from": "2026-09-16", "to": "2026-09-16"})

    assert data_rows(workbook["Summary"], 6) == [
        ["Cream cakes", "TL-0388", 3, 0, 0, 0, None, 1, datetime(2026, 9, 16, 10, 30), 4.3],
    ]
    assert data_rows(workbook["Times above 5 °C"], 1) == []


def test_export_marks_err_readings(client):
    client.post("/api/uploads", files=[("files", ("TL-0388.csv", b"time,temperature\n2026-09-16 10:00,4.6\n2026-09-16 10:15,ERR\n", "text/csv"))])

    _, workbook = export(client, branch_id(client, "Rishon LeZion"), **{"from": "2026-09-16", "to": "2026-09-16"})

    assert data_rows(workbook["Summary"], 6) == [
        ["Cream cakes", "TL-0388", 2, 1, 0, 0, None, 0, datetime(2026, 9, 16, 10, 15), "ERR"],
    ]
    assert [row[4] for row in data_rows(workbook["Readings"], 1)] == [4.6, "ERR"]
