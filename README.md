# cool-fridges

Upload fridge temperature-logger files, see which fridges are in trouble, and print an inspector-ready report.
Design notes and decisions are in [NOTES.md](NOTES.md), and the build plan is in [PLAN.md](PLAN.md).

## Run it (Docker, recommended)

Needs Docker Desktop (or Docker Engine with Compose v2).

```bash
git clone <this repo> && cd cool-fridges
docker compose up --build
```

Open **http://localhost:8080**. The API is also on http://localhost:8000 (interactive docs at `/docs`).

The database is PostgreSQL 18 in the `db` service. Data is kept in the `pg-data` Docker volume between restarts. To look inside: `docker compose exec db psql -U cool -d cool_fridges`. To start from an empty database:

```bash
docker compose down -v
```

## Try it

1. Open **Upload** and choose the files in `sample-data/clean/` (one week of readings for three loggers).
2. Upload them. Each file shows how many readings were read and how many were new; uploading again adds 0.
3. Open **Fridges** and tap a fridge to see its temperature chart against the 5°C line. Rishon LeZion · Cream cakes shows the warm-up on 16–17 Sep. Change the dates to look at another range.

The sample files are made by `python3 sample-data/generate_clean.py` (same output every run).

## Run the tests

```bash
docker compose run --rm api pytest
```

Tests use a separate `cool_fridges_test` database on the same Postgres server (created automatically and emptied before each test), so your data is never touched.

## Run without Docker

Needs Python 3.12+, Node 22+, and Docker for the database only.

```bash
# Terminal 1: database on localhost:5433 (5433 so it doesn't clash with a locally installed Postgres)
docker compose up db

# Terminal 2: API on :8000 (connects to localhost:5433 by default; override with DATABASE_URL)
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload

# Terminal 3: frontend on :5173 (proxies /api to :8000)
cd frontend
npm install
npm run dev
```

Open **http://localhost:5173**.
