# cool-fridges

Upload fridge temperature-logger files, see which fridges are in trouble, and print an inspector-ready report.
Design notes and decisions are in [NOTES.md](NOTES.md), and the build plan is in [plans/](plans/): [Phase 1](plans/phase-1.md) (the happy path) and [Phase 2](plans/phase-2.md) (the messy data).

## Run it (Docker, recommended)

Needs Docker Desktop (or Docker Engine with Compose v2), and ports 8080, 8000 and 5433 free.

```bash
git clone https://github.com/Yanay-Sella/cool-fridges.git && cd cool-fridges
docker compose up --build
```

The first build downloads the base images and takes a minute or two. Open **http://localhost:8080**. The API is also on http://localhost:8000 (interactive docs at `/docs`).

The database is PostgreSQL 18 in the `db` service. Data is kept in the `pg-data` Docker volume between restarts. To look inside: `docker compose exec db psql -U cool -d cool_fridges`. To start from an empty database:

```bash
docker compose down -v
```

There are no migrations: the schema is applied with `CREATE TABLE IF NOT EXISTS`, so when an update changes an existing table (Phase 2 made `readings.temp_c` nullable for `ERR` readings), run `docker compose down -v` once and upload the files again.

## Try it

1. Open **Upload** and choose one of the files in `sample-data/clean/` (one week, 14–20 Sep, for three loggers, plus TL-0417's week before). Files go in one at a time: the form fills in the logger number from the file name. The app starts knowing only the branches, fridges and loggers, not which logger is in which fridge, so pick the fridge for each logger's first file: TL-0512 → Dairy · Jerusalem, TL-0388 → Cream cakes · Rishon LeZion, `TL-0417_2026-09-07.csv` → Walk-in · Tel Aviv. After that the form preselects it.
2. TL-0417 moved to Display 2 on 17 Sep, in the middle of its `2026-09-14` file: upload that file with **Display 2 · Tel Aviv** and **In this fridge since** 17 Sep. The Walk-in then has data for 7–16 Sep (its page opens on the last 7 days, 10–16 Sep; set **From** to 7 Sep to see both files) and Display 2 from 17 Sep, and the upload result says which days went where. Files can come in any order: uploading the 14 Sep file first gives the same result. Each upload shows how many readings were read and how many were new; uploading again adds 0. A logger number the app doesn't know yet is set up from the same form (its unit and how it writes dates).
3. Open **Fridges** and tap a fridge to see its temperature chart against the 5°C line. Rishon LeZion · Cream cakes shows the warm-up on 16–17 Sep. Change the dates to look at another range.
4. The overview repeats fridges that went above 5°C at the top under **Needs attention**; they also stay under their branch. Under it, **Missing data** lists fridges with no recent readings or no logger: after the clean files that is Tel Aviv · Walk-in (its logger moved out on 17 Sep) and Haifa · Dairy (no file yet), which is expected. Each fridge page lists every time above 5°C (start, end, how long, highest temperature) and shades them on the chart.
5. On a fridge page, press **Inspector report** for a printable one-page report of the chosen dates, then **Print / Save PDF**.

6. To get Excel: on a fridge page, **Export to Excel** downloads that fridge for the dates on the chart. On the overview, pick the dates under **Excel export** and press **Export** next to a branch for the whole branch. Each workbook has a summary, the times above 5°C and the readings.

7. The messy files in `sample-data/messy/` each plant one of the traps from Summer's email. They are for the same week as the clean files, and some are for the same loggers. A reading already stored is kept, so **start from an empty database** (`docker compose down -v`, then `docker compose up --build`) and upload the messy files _instead of_ the clean ones, one at a time. The database is empty again, so pick each file's fridge: TL-0231 → Dairy · Haifa, TL-0512 → Dairy · Jerusalem, TL-0417 → Walk-in · Tel Aviv, TL-0388 → Cream cakes · Rishon LeZion. Upload `TL-0231_2026-09-14.csv` (Haifa): its logger writes °F and day/month dates, and the app stores it in °C, so Haifa · Dairy shows ~3–4 °C instead of a fake 38 °C emergency. A file whose values don't fit the logger's unit (e.g. °F numbers from a °C logger) is refused, naming the logger. The same file has an `ERR` at Mon 14 Sep 06:30: the upload result counts it, and the fridge page marks it on the chart and lists it as a failed reading, instead of crashing or dropping it. `TL-0512_2026-09-14.csv` (Jerusalem) has no readings from 06:15 to 08:30 on Mon 14 Sep: the chart line breaks there, the gap is shaded grey and listed on the fridge page and the report, and nothing is filled in. A time above 5°C next to a gap is shown as "at least X, up to Y". `TL-0417_2026-09-14.csv` (Tel Aviv) has its columns the other way round (`temperature,time`), the 05:45 row listed after 06:30, and a door opening on Mon 14 Sep (4.1 → 9.4 → 4.3 °C): the Walk-in stays "OK" on the overview, and its fridge page lists the 9.4 °C reading as a brief spike instead of an alarm. `TL-0388_2026-09-14.xlsx` (Rishon) is an Excel file with real date cells: it is read with the same rules as a CSV, and gives the same warm-up as the clean CSV.

The sample files are made by `python3 sample-data/generate_clean.py` and `python3 sample-data/generate_messy.py` (same data every run; the generators need Python 3 with openpyxl, `pip install openpyxl`).

## Run the tests

```bash
docker compose run --rm --build api pytest
```

Tests use a separate `cool_fridges_test` database on the same Postgres server (created automatically and emptied before each test), so your data is never touched.

## Run without Docker

Needs Python 3.12+, Node 22+, and Docker for the database only.

```bash
# Terminal 1: database on localhost:5433 (5433 so it doesn't clash with a locally installed Postgres)
docker compose up db

# Terminal 2: API on :8000 (connects to localhost:5433 by default; override with DATABASE_URL)
cd backend
python3 -m venv .venv && source .venv/bin/activate   # python3 must be 3.12+; if it is older, use e.g. python3.12 -m venv .venv
pip install -r requirements.txt
uvicorn app.main:app --reload

# Terminal 3: frontend on :5173 (proxies /api to :8000)
cd frontend
npm install
npm run dev
```

Open **http://localhost:5173**.
