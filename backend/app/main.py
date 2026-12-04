import sqlite3
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.responses import JSONResponse

from app import db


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
