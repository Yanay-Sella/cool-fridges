import sqlite3
from contextlib import asynccontextmanager

from fastapi import FastAPI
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
