from contextlib import asynccontextmanager
from datetime import date, timedelta
from urllib.parse import quote

import psycopg
from fastapi import Depends, FastAPI, Form, HTTPException, Query, UploadFile
from fastapi.responses import JSONResponse, Response

from app import db
from app.excursions import GAP_LIMIT_MINUTES, LIMIT_C, MIN_EXCURSION_READINGS, find_brief_spikes, find_excursions, find_gaps
from app.export import build_workbook
from app.parsing import UploadError, parse_logger_file

# A fridge whose last good reading is further behind the newest data in the app than this is missing data.
STALE_LIMIT = timedelta(days=1)


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init_db()
    yield


app = FastAPI(title="cool-fridges", lifespan=lifespan)


@app.get("/api/health")
def health():
    try:
        with db.connect() as conn:
            conn.execute("SELECT 1")
    except psycopg.Error as err:
        return JSONResponse(status_code=503, content={"status": "error", "db": str(err)})
    return {"status": "ok", "db": "ok"}


@app.get("/api/fridges")
def list_fridges(conn: psycopg.Connection = Depends(db.get_conn)):
    """All fridges grouped by branch, each with the logger assigned to it today (or null)."""
    rows = conn.execute(
        """
        SELECT b.id AS branch_id, b.name AS branch_name,
               f.id AS fridge_id, f.name AS fridge_name,
               a.logger_id AS current_logger
        FROM fridges f
        JOIN branches b ON b.id = f.branch_id
        LEFT JOIN logger_assignments a
               ON a.fridge_id = f.id
              AND a.start_date <= CURRENT_DATE
              AND (a.end_date IS NULL OR a.end_date > CURRENT_DATE)
        ORDER BY b.name, f.name
        """
    ).fetchall()

    branches = {}
    for row in rows:
        branch = branches.setdefault(
            row["branch_id"], {"id": row["branch_id"], "name": row["branch_name"], "fridges": []}
        )
        branch["fridges"].append(
            {"id": row["fridge_id"], "name": row["fridge_name"], "current_logger": row["current_logger"]}
        )
    return list(branches.values())


def fridge_with_readings(conn: psycopg.Connection, fridge_id: int, from_: date | None, to: date | None) -> dict:
    """A fridge and its readings between two days (inclusive); no dates means its last 7 days with data."""
    fridge = conn.execute(
        "SELECT f.id, f.name, b.name AS branch FROM fridges f JOIN branches b ON b.id = f.branch_id"
        " WHERE f.id = %s",
        (fridge_id,),
    ).fetchone()
    if fridge is None:
        raise HTTPException(status_code=404, detail="No such fridge.")

    # A reading belongs to this fridge only if its logger was assigned here on that date.
    fridge_readings_sql = """
        FROM readings r
        JOIN logger_assignments a
          ON a.logger_id = r.logger_id
         AND a.fridge_id = %(fridge_id)s
         AND r.ts >= a.start_date
         AND (a.end_date IS NULL OR r.ts < a.end_date)
    """

    if from_ is None or to is None:
        latest = conn.execute(
            f"SELECT max(r.ts) AS ts {fridge_readings_sql}", {"fridge_id": fridge_id}
        ).fetchone()["ts"]
        if latest is None:
            return {"fridge": fridge, "from": from_, "to": to, "readings": []}
        to = to or latest.date()
        from_ = from_ or to - timedelta(days=6)
    if from_ > to:
        raise HTTPException(status_code=400, detail="The start date is after the end date.")

    readings = conn.execute(
        f"""
        SELECT r.ts, r.temp_c, r.logger_id {fridge_readings_sql}
        WHERE r.ts >= %(from)s AND r.ts < %(to_exclusive)s
        ORDER BY r.ts
        """,
        {"fridge_id": fridge_id, "from": from_, "to_exclusive": to + timedelta(days=1)},
    ).fetchall()
    return {"fridge": fridge, "from": from_, "to": to, "readings": readings}


@app.get("/api/fridges/{fridge_id}/readings")
def fridge_readings(
    fridge_id: int,
    from_: date | None = Query(None, alias="from"),
    to: date | None = None,
    conn: psycopg.Connection = Depends(db.get_conn),
):
    """A fridge's readings between two days (inclusive), from whichever logger was in it at the time, and its gaps."""
    data = fridge_with_readings(conn, fridge_id, from_, to)
    return {**data, "gap_limit_minutes": GAP_LIMIT_MINUTES, "gaps": find_gaps(data["readings"])}


@app.get("/api/fridges/{fridge_id}/excursions")
def fridge_excursions(
    fridge_id: int,
    from_: date | None = Query(None, alias="from"),
    to: date | None = None,
    conn: psycopg.Connection = Depends(db.get_conn),
):
    """The times a fridge was above the limit between two days (inclusive), and the brief spikes that don't count."""
    data = fridge_with_readings(conn, fridge_id, from_, to)
    return {
        "fridge": data["fridge"],
        "from": data["from"],
        "to": data["to"],
        "limit_c": LIMIT_C,
        "min_excursion_readings": MIN_EXCURSION_READINGS,
        "excursions": find_excursions(data["readings"]),
        "brief_spikes": find_brief_spikes(data["readings"]),
    }


@app.get("/api/overview")
def overview(conn: psycopg.Connection = Depends(db.get_conn)):
    """Every fridge with its last reading, excursion count over its last 7 days of data and missing data; problems first."""
    # Each fridge's last good reading (ERR is missing data), through the logger that was in it on that date.
    last_good = {
        row["fridge_id"]: row["ts"]
        for row in conn.execute(
            """
            SELECT a.fridge_id, max(r.ts) AS ts
            FROM readings r
            JOIN logger_assignments a
              ON a.logger_id = r.logger_id
             AND r.ts >= a.start_date
             AND (a.end_date IS NULL OR r.ts < a.end_date)
            WHERE r.temp_c IS NOT NULL
            GROUP BY a.fridge_id
            """
        ).fetchall()
    }
    # Measured against the newest data, not today: files arrive in batches, so "today" is usually empty.
    newest = max(last_good.values(), default=None)

    fridges = []
    for branch in list_fridges(conn):
        for fridge in branch["fridges"]:
            data = fridge_with_readings(conn, fridge["id"], None, None)
            readings = data["readings"]
            excursions = len(find_excursions(readings))
            if not any(r["temp_c"] is not None for r in readings):
                status = "no_data"  # nothing to judge, including a stretch of only ERR readings
            elif excursions > 0:
                status = "problem"
            else:
                status = "ok"

            # Separate from the status: a fridge can be above 5°C and also be missing data.
            missing_data = []
            if not readings:
                missing_data.append("no_readings")
            elif fridge["id"] not in last_good or newest - last_good[fridge["id"]] > STALE_LIMIT:
                missing_data.append("stale")
            if fridge["current_logger"] is None:
                missing_data.append("no_logger")

            fridges.append({
                **fridge,
                "branch_id": branch["id"],
                "branch": branch["name"],
                "from": data["from"],
                "to": data["to"],
                "last_reading": {"ts": readings[-1]["ts"], "temp_c": readings[-1]["temp_c"]} if readings else None,
                "last_good_reading_ts": last_good.get(fridge["id"]),
                "excursions": excursions,
                "status": status,
                "missing_data": missing_data,
            })

    status_order = {"problem": 0, "ok": 1, "no_data": 2}
    fridges.sort(key=lambda f: status_order[f["status"]])  # stable: keeps branch / fridge order within a status
    return fridges


def xlsx_response(content: bytes, filename: str) -> Response:
    """Send an .xlsx file as a download named `filename`."""
    return Response(
        content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        # filename* (UTF-8, percent-encoded) keeps non-Latin branch names working in the header.
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(filename.replace(' ', '-'))}"},
    )


@app.get("/api/branches/{branch_id}/export.xlsx")
def export_branch(
    branch_id: int,
    from_: date = Query(alias="from"),
    to: date = Query(),
    conn: psycopg.Connection = Depends(db.get_conn),
):
    """An Excel workbook with every fridge of one branch between two days (inclusive)."""
    branch = conn.execute("SELECT name FROM branches WHERE id = %s", (branch_id,)).fetchone()
    if branch is None:
        raise HTTPException(status_code=404, detail="No such branch.")

    fridges = []
    for row in conn.execute("SELECT id FROM fridges WHERE branch_id = %s ORDER BY name", (branch_id,)).fetchall():
        data = fridge_with_readings(conn, row["id"], from_, to)
        fridges.append({
            "name": data["fridge"]["name"],
            "readings": data["readings"],
            "excursions": find_excursions(data["readings"]),
            "brief_spikes": find_brief_spikes(data["readings"]),
        })

    content = build_workbook(branch["name"], branch["name"], from_, to, fridges)
    return xlsx_response(content, f"cool-fridges_{branch['name']}_{from_}_{to}.xlsx")


@app.get("/api/fridges/{fridge_id}/export.xlsx")
def export_fridge(
    fridge_id: int,
    from_: date = Query(alias="from"),
    to: date = Query(),
    conn: psycopg.Connection = Depends(db.get_conn),
):
    """An Excel workbook for one fridge between two days (inclusive): the same days its chart shows."""
    data = fridge_with_readings(conn, fridge_id, from_, to)
    fridge = data["fridge"]
    fridges = [{
        "name": fridge["name"],
        "readings": data["readings"],
        "excursions": find_excursions(data["readings"]),
        "brief_spikes": find_brief_spikes(data["readings"]),
    }]

    content = build_workbook(f"{fridge['branch']} · {fridge['name']}", fridge["branch"], from_, to, fridges)
    return xlsx_response(content, f"cool-fridges_{fridge['branch']}_{fridge['name']}_{from_}_{to}.xlsx")


@app.get("/api/loggers")
def list_loggers(conn: psycopg.Connection = Depends(db.get_conn)):
    """Every logger with its unit, date order and latest fridge (until is null while it's still there)."""
    return conn.execute(
        """
        SELECT DISTINCT ON (l.id) l.id, l.unit, l.date_order,
               a.fridge_id, f.name AS fridge, b.name AS branch, a.start_date AS since, a.end_date AS until
        FROM loggers l
        LEFT JOIN logger_assignments a ON a.logger_id = l.id
        LEFT JOIN fridges f ON f.id = a.fridge_id
        LEFT JOIN branches b ON b.id = f.branch_id
        ORDER BY l.id, a.start_date DESC
        """
    ).fetchall()


@app.post("/api/uploads")
def upload_logger_file(
    file: UploadFile,
    logger_id: str = Form(),
    fridge_id: int = Form(),
    since: date | None = Form(None),
    unit: str | None = Form(None),
    date_order: str | None = Form(None),
    conn: psycopg.Connection = Depends(db.get_conn),
):
    """Store one logger file; the form says which logger wrote it and which fridge it is in (recording a move)."""
    filename = file.filename or "(no name)"
    logger_id = logger_id.strip().upper()
    try:
        if not logger_id:
            raise UploadError("Enter the logger number, e.g. TL-0417.")
        fridge = conn.execute(
            "SELECT f.name, b.name AS branch FROM fridges f JOIN branches b ON b.id = f.branch_id WHERE f.id = %s",
            (fridge_id,),
        ).fetchone()
        if fridge is None:
            raise UploadError("That fridge doesn't exist any more. Reload the page and pick it again.")

        logger = conn.execute("SELECT unit, date_order FROM loggers WHERE id = %s", (logger_id,)).fetchone()
        new_logger = logger is None
        if new_logger:
            if unit not in ("C", "F") or date_order not in ("YMD", "DMY"):
                raise UploadError(f"{logger_id} is a new logger: choose its unit (°C or °F) and how it writes dates.")
            logger = {"unit": unit, "date_order": date_order}
        readings = parse_logger_file(file.file.read(), filename, logger_id, logger["unit"], logger["date_order"])

        # A logger's fridge only changes when the form names a different fridge than its latest one.
        latest = conn.execute(
            "SELECT a.id, a.fridge_id, a.start_date, a.end_date, f.name AS fridge, b.name AS branch"
            " FROM logger_assignments a JOIN fridges f ON f.id = a.fridge_id JOIN branches b ON b.id = f.branch_id"
            " WHERE a.logger_id = %s ORDER BY a.start_date DESC LIMIT 1",
            (logger_id,),
        ).fetchone()
        moved_since = None
        replaced = None
        if latest is None or latest["fridge_id"] != fridge_id:
            moved_since = since or min(ts for ts, _ in readings).date()
            # Moves only go forward: the upload form never rewrites where a logger was before.
            if latest is not None and moved_since <= latest["start_date"]:
                raise UploadError(
                    f"{logger_id} has been in {latest['fridge']} · {latest['branch']} since "
                    f"{latest['start_date']:%-d %b %Y}. Enter a later date for the day it moved."
                )
            if latest is not None and latest["end_date"] is not None and moved_since < latest["end_date"]:
                raise UploadError(
                    f"{logger_id} was in {latest['fridge']} · {latest['branch']} until "
                    f"{latest['end_date']:%-d %b %Y}. Enter that date or a later one for the day it moved."
                )
            # One logger per fridge: a logger still in the chosen fridge is taken out of it from the same day.
            replaced = conn.execute(
                "SELECT id, logger_id, start_date FROM logger_assignments"
                " WHERE fridge_id = %s AND end_date IS NULL AND logger_id <> %s",
                (fridge_id, logger_id),
            ).fetchone()
            if replaced is not None and moved_since <= replaced["start_date"]:
                raise UploadError(
                    f"{fridge['name']} · {fridge['branch']} has had logger {replaced['logger_id']} since "
                    f"{replaced['start_date']:%-d %b %Y}. Enter a later date for the day {logger_id} went in."
                )
    except UploadError as err:
        return {"filename": filename, "ok": False, "error": str(err)}

    with conn.transaction():  # the logger, its move and its readings are stored together, or not at all
        if new_logger:
            conn.execute(
                "INSERT INTO loggers (id, unit, date_order) VALUES (%s, %s, %s)", (logger_id, unit, date_order)
            )
        if moved_since is not None:
            if latest is not None and latest["end_date"] is None:
                conn.execute("UPDATE logger_assignments SET end_date = %s WHERE id = %s", (moved_since, latest["id"]))
            if replaced is not None:
                conn.execute("UPDATE logger_assignments SET end_date = %s WHERE id = %s", (moved_since, replaced["id"]))
            conn.execute(
                "INSERT INTO logger_assignments (logger_id, fridge_id, start_date) VALUES (%s, %s, %s)",
                (logger_id, fridge_id, moved_since),
            )

        upload_id = conn.execute(
            "INSERT INTO uploads (filename, logger_id, rows_read) VALUES (%s, %s, %s) RETURNING id",
            (filename, logger_id, len(readings)),
        ).fetchone()["id"]
        with conn.cursor() as cur:
            # DO NOTHING: readings already stored (same logger + time) are skipped, so re-uploads add nothing.
            cur.executemany(
                "INSERT INTO readings (logger_id, ts, temp_c, upload_id) VALUES (%s, %s, %s, %s)"
                " ON CONFLICT (logger_id, ts) DO NOTHING",
                [(logger_id, ts, temp_c, upload_id) for ts, temp_c in readings],
            )
            rows_added = cur.rowcount
        conn.execute("UPDATE uploads SET rows_added = %s WHERE id = %s", (rows_added, upload_id))

        # Readings from days the logger wasn't in any fridge are stored, but no fridge shows them.
        assignments = conn.execute(
            "SELECT start_date, end_date FROM logger_assignments WHERE logger_id = %s", (logger_id,)
        ).fetchall()
        unassigned = sum(
            1
            for ts, _ in readings
            if not any(a["start_date"] <= ts.date() and (a["end_date"] is None or ts.date() < a["end_date"]) for a in assignments)
        )

    return {
        "filename": filename,
        "ok": True,
        "logger_id": logger_id,
        "fridge": fridge["name"],
        "branch": fridge["branch"],
        "new_logger": new_logger,
        "moved_since": moved_since,
        "replaced_logger": replaced["logger_id"] if replaced else None,
        "rows_read": len(readings),
        "rows_added": rows_added,
        "error_readings": sum(1 for _, temp_c in readings if temp_c is None),
        "unassigned_readings": unassigned,
    }
