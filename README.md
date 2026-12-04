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

Data is kept in the `db-data` Docker volume between restarts. To start from an empty database:

```bash
docker compose down -v
```

## Try it

1. Open **Upload** and choose the files in `sample-data/clean/` (one week of readings for three loggers).
2. Upload them. Each file shows how many readings were read and how many were new; uploading again adds 0.

The sample files are made by `python3 sample-data/generate_clean.py` (same output every run).

## Run the tests

```bash
docker compose run --rm api pytest
```

## Run without Docker

Needs Python 3.12+ and Node 22+.

```bash
# Terminal 1: API on :8000
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
DB_PATH=./cool-fridges.db uvicorn app.main:app --reload

# Terminal 2: frontend on :5173 (proxies /api to :8000)
cd frontend
npm install
npm run dev
```

Open **http://localhost:5173**.
