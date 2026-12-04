import sqlite3
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, UploadFile
from fastapi.responses import JSONResponse

from app import db
from app.parsing import UploadError, logger_id_from_filename, parse_logger_csv


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init_db()
    yield


app = FastAPI(title="cool-fridges", lifespan=lifespan)


@app.get("/api/health")
def health():
    try:
        conn = db.connect()
        try:
            conn.execute("SELECT 1")
        finally:
            conn.close()
    except sqlite3.Error as err:
        return JSONResponse(status_code=503, content={"status": "error", "db": str(err)})
    return {"status": "ok", "db": "ok"}


@app.get("/api/fridges")
def list_fridges(conn: sqlite3.Connection = Depends(db.get_conn)):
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
              AND a.start_date <= date('now')
              AND (a.end_date IS NULL OR a.end_date > date('now'))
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


@app.post("/api/uploads")
def upload_logger_files(files: list[UploadFile], conn: sqlite3.Connection = Depends(db.get_conn)):
    """Store the readings of one or more logger files; returns one result per file."""
    results = []
    for upload in files:
        filename = upload.filename or "(no name)"
        try:
            logger_id = logger_id_from_filename(filename)
            logger = conn.execute(
                "SELECT unit, date_order FROM loggers WHERE id = ?", (logger_id,)
            ).fetchone()
            if logger is None:
                raise UploadError(f"Logger {logger_id} isn't set up yet, so we don't know which fridge it's in.")
            if logger["unit"] != "C" or logger["date_order"] != "YMD":
                # Reading °F / day-month files is Phase 2; refuse rather than store wrong numbers.
                raise UploadError(f"Logger {logger_id} writes °F and day/month dates, which can't be read yet.")
            readings = parse_logger_csv(upload.file.read())
        except UploadError as err:
            results.append({"filename": filename, "ok": False, "error": str(err)})
            continue

        with conn:  # one transaction per file: all of it is stored, or none
            upload_id = conn.execute(
                "INSERT INTO uploads (filename, logger_id, uploaded_at, rows_read)"
                " VALUES (?, ?, datetime('now'), ?)",
                (filename, logger_id, len(readings)),
            ).lastrowid
            # OR IGNORE: readings already stored (same logger + time) are skipped, so re-uploads add nothing.
            rows_added = conn.executemany(
                "INSERT OR IGNORE INTO readings (logger_id, ts, temp_c, upload_id) VALUES (?, ?, ?, ?)",
                [(logger_id, ts, temp_c, upload_id) for ts, temp_c in readings],
            ).rowcount
            conn.execute("UPDATE uploads SET rows_added = ? WHERE id = ?", (rows_added, upload_id))

        results.append({
            "filename": filename,
            "ok": True,
            "logger_id": logger_id,
            "rows_read": len(readings),
            "rows_added": rows_added,
        })
    return results
