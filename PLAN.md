# PLAN.md — build plan for cool-fridges

How we build the app, in order. Read with `CLAUDE.md` (the why) and `NOTES.md` (decisions made).

## How the plan works

- The work is split into **vertical slices**. Each slice is one feature built through every layer: database → API → UI → test. There is no "do the backend first, then the frontend".
- **Slice 0** sets up the whole architecture with almost no features: Docker Compose, both services, the database, libraries and tests, all connected end to end.
- **Slices 1–5** build the **basic happy path**: clean files in, dashboard and report out.
- **Phase 2** (the messy data rules, constraints and extras) is only **listed** at the end. We plan it in detail once the basics run.
- After every slice the app must still start with `docker compose up --build`, and it must work.

## Decisions to confirm before Slice 0

Each row has a recommended default. Nothing gets installed until the row is confirmed.

| # | Decision | Recommended | Alternatives |
|---|---|---|---|
| D1 | Frontend framework | **Vite + React + TypeScript**: small, fast, no server rendering needed | Next.js (too much for 4 screens); server-rendered HTML from Python (one language, but drops TS) |
| D2 | Compose layout | **2 services**: `api` (FastAPI) + `web` (nginx serves the built React app and proxies `/api` to `api`) | 1 container where FastAPI also serves the built frontend (fewer parts, but mixes the two) |
| D3 | Database | ~~SQLite via stdlib `sqlite3`~~ → **PostgreSQL 18 + `psycopg` 3, plain SQL in one `schema.sql`** (changed by the user after Slice 2) | SQLite (the original default); an ORM (SQLAlchemy / SQLModel) |
| D4 | Chart library | **Recharts**: React components, has a built-in reference line for 5°C | Chart.js via react-chartjs-2 |
| D5 | Styling | ~~Plain CSS~~ → **Tailwind v4** (changed by the user after Slice 2) | Plain CSS (the original default) |
| D6 | Which logger a file belongs to | **From the file name** (`TL-0512_*.csv`); reject the upload with a clear message if it's missing | Pick the logger on the upload form |
| D7 | Logger ↔ fridge link | **Dated assignments table from day one**: readings belong to a *logger*, and a fridge's readings come from whichever logger was in it on that date | Fixed logger = fridge (breaks on the TL-0417 move) |

## Fixed stack (already agreed in CLAUDE.md)

- Backend: Python 3.12, FastAPI, uvicorn, pytest + FastAPI `TestClient`. Dependencies in `requirements.txt`.
- Excel files: `openpyxl` (added for the Slice 6 export; it will also read `.xlsx` uploads in Phase 2).
- Frontend: TypeScript, Node 22, `react-router-dom` for pages, Recharts for charts (from Slice 3), Tailwind v4 for styling (no other CSS), plain `fetch` for the API (no data library).
- Storage: PostgreSQL 18 (`db` compose service, `pg-data` volume, host port 5433). Tests use a separate `cool_fridges_test` database.
- No new library beyond this list without asking first.

## Target repo layout

```
cool-fridges/
  docker-compose.yml
  README.md  NOTES.md  PLAN.md  CLAUDE.md
  backend/
    Dockerfile
    requirements.txt
    app/
      main.py         # FastAPI app and routes (split only when it gets long)
      db.py           # connect, apply schema.sql, load seed
      schema.sql
      seed.json       # branches, fridges, loggers, assignments
    tests/
  frontend/
    Dockerfile        # node build stage → nginx stage
    nginx.conf        # serves the SPA, proxies /api → api:8000
    package.json  vite.config.ts  tsconfig.json
    src/
      main.tsx  App.tsx  api.ts  styles.css
      pages/
  sample-data/
    clean/            # Phase 1: well-formed files
```

Ports: web on **http://localhost:8080**, api on **:8000**. In local dev, Vite runs on :5173 and proxies `/api` to :8000.

## Rules for every slice

1. Read `CLAUDE.md` and this file first. Build **only** what the slice lists. Anything outside it goes under "Not in this slice" or Phase 2.
2. Keep it simple and explicit (see the developer guidelines). No helpers used once, no abstractions for later.
3. Every backend behaviour added in a slice gets a pytest test. The frontend is checked with `npm run build` (which includes the type check) and by clicking through the page.
4. A slice is done only when **every "Done when" check passes**. Run them and report the results; don't assume.
5. Add any decision made along the way to `NOTES.md` as one bullet with a one-line reason.
6. Each slice ends with its changes left as local edits plus a suggested commit message. The user commits and pushes; Claude never does.

---

## Slice 0: Walking skeleton

**Goal:** the full architecture runs end to end and does one trivial thing.

- **Backend:** FastAPI app with `GET /api/health` → `{"status": "ok", "db": "ok"}`. Startup connects to the database (originally a SQLite file; Postgres since D3 changed) and runs `schema.sql` with `CREATE TABLE IF NOT EXISTS`. The schema starts empty; each later slice adds its tables. `Dockerfile` based on `python:3.12-slim`.
- **Frontend:** Vite + React + TS app. The home page calls `/api/health` and shows "API: ok" or an error. Multi-stage `Dockerfile`: node build → nginx. `nginx.conf` proxies `/api/`.
- **Compose:** services `api` and `web` (plus `db` since D3 changed), a named volume for the data, and `web` depends on `api`.
- **Tests:** `backend/tests/test_health.py` runs against a temporary DB file.
- **Repo:** add `node_modules/`, `dist/`, `__pycache__/`, `.venv/` and `*.db` to `.gitignore`. Add a README stub with the `docker compose up --build` steps and the native run steps (uvicorn + `npm run dev`).

**Done when**
- `docker compose up --build` → http://localhost:8080 shows "API: ok".
- `docker compose down && docker compose up` → the DB file still exists (the volume works).
- `docker compose run --rm api pytest` passes, and `cd frontend && npm run build` passes.

**Not in this slice:** any domain tables, UI design or routing beyond the one page.

---

## Slice 1: Branches, fridges and loggers

**Goal:** the app knows *what exists* and *which logger is in which fridge*, because the logger files don't say.

- **DB:** add these tables:
  - `branches(id, name)`
  - `fridges(id, branch_id, name)`
  - `loggers(id TEXT PRIMARY KEY, unit TEXT DEFAULT 'C', date_order TEXT DEFAULT 'YMD')`
  - `logger_assignments(logger_id, fridge_id, start_date, end_date NULL)`

  `unit` and `date_order` are stored now and used in Phase 2.
- **Seed:** `seed.json` holds the 4 branches from the email (Jerusalem, Tel Aviv, Haifa, Rishon LeZion) and their fridges and loggers, including TL-0417 moving Walk-in → Display 2 on 2026-09-17. It is loaded on startup only if the tables are empty.
- **API:** `GET /api/fridges` → fridges grouped by branch, each with its current logger.
- **Frontend:** an Overview page (`/`) listing fridge cards grouped by branch, laid out for phones first.
- **Tests:** the seed loads once (no duplicates on restart), and the current logger for a fridge follows the dated assignment.

**Done when:** the overview shows every seeded fridge under its branch; restarting doesn't duplicate rows; pytest passes.

**Not in this slice:** editing fridges or assignments in the UI.

---

## Slice 2: Upload clean logger files

**Goal:** Summer uploads a file, and its readings are stored against the right logger.

- **Sample data:** `sample-data/clean/` gets a week of 15-minute readings for each seeded °C logger (Haifa's °F logger waits for Phase 2; its uploads are refused with a clear message until then). Columns are `time,temperature`, in ISO times and °C, and the file name starts with the logger ID. The Rishon file includes a slow warm-up so later slices have something to find.
- **DB:**
  - `uploads(id, filename, logger_id, uploaded_at, rows_read, rows_added)`
  - `readings(logger_id, ts TEXT, temp_c REAL, upload_id, UNIQUE(logger_id, ts))`
- **Backend:** `POST /api/uploads` (multipart, one or more files). For each file: take the logger ID from the file name (D6), parse the CSV with the stdlib `csv` module, and insert with `ON CONFLICT DO NOTHING` (originally SQLite's `INSERT OR IGNORE`), so a re-upload adds nothing. The response is a per-file summary `{filename, logger_id, rows_read, rows_added}` or a clear error message.
- **Frontend:** an Upload page (`/upload`) with a file picker (multiple files) and a result line per file.
- **Tests:** a clean file is stored correctly; uploading the same file twice adds 0 rows; an unknown logger or a missing logger in the name gives a readable error, not a 500.

**Done when:** all of `sample-data/clean/` uploads through the UI and the summaries are right; a second upload reports 0 added; pytest passes.

**Not in this slice:** xlsx, moved columns, °F, `ERR`, day/month dates (all Phase 2).

---

## Slice 3: Fridge page with chart

**Goal:** open a fridge and see its temperature over time against the 5°C line.

- **Backend:** `GET /api/fridges/{id}/readings?from=&to=` → readings for that fridge, sorted by time. Readings are joined through `logger_assignments` by date, so a fridge gets data only from the logger that was in it at the time. All queries `ORDER BY ts`.
- **Frontend:** a Fridge page (`/fridges/:id`) with a Recharts line chart, a dashed 5°C reference line and a simple date-range picker (default: the latest uploaded week). The fridge cards on the overview link here.
- **Tests:** after TL-0417 moved, its readings appear under Display 2 and no longer under Walk-in.

**Done when:** each seeded fridge shows its chart; the Rishon warm-up is visibly above the line; pytest passes.

---

## Slice 4: Excursions and overview status

**Goal:** answer *"when did it go above 5°C and for how long?"*, and put fridges with problems at the top.

- **Backend:** an excursion detector, a single plain function. It takes a fridge's sorted readings and returns the runs of consecutive readings above 5°C as `{start, end, duration_minutes, max_temp}`. The threshold is a single named constant.
  - `GET /api/fridges/{id}/excursions?from=&to=`
  - `GET /api/overview` → each fridge with its last reading, number of excursions in the range, and `status` (`ok` | `problem`).
- **Frontend:**
  - Fridge page: excursions shown as a list and as shaded bands on the chart.
  - Overview: cards show the last temp and a status colour, with problem fridges first.
- **Tests:** the detector on hand-made reading lists: no excursion, one excursion, an excursion at the start or end of the data, and two separate excursions.

**Done when:** Rishon cream cakes appears as a problem at the top of the overview, and its fridge page lists the excursion with the right start, end and duration; pytest passes.

**Not in this slice:** spike vs. real excursion, gaps, early warning (Phase 2: these are the "rules").

---

## Slice 5: Inspector report

**Goal:** a page Summer can print or save as PDF and hand to the inspector.

- **Frontend:** a Report page (`/fridges/:id/report?from=&to=`) showing:
  - branch, fridge, logger(s) used and the date range
  - an excursion table (start, end, duration, max temp)
  - a small chart
  - a "generated at" line

  `@media print` CSS hides the navigation. There is a "Print / Save PDF" button that calls `window.print()`, and the Fridge page links here.
- **Backend:** none new; it reuses the endpoints from Slices 3 and 4.

**Done when:** printing the Rishon report from the browser gives a clean one-page PDF with the right excursion.

---

## Slice 6: Excel export per branch (added after Slice 5, at the user's request)

**Goal:** Summer can download a branch's or a fridge's data for chosen dates as an Excel file. The user decided: openpyxl in the backend, three sheets, an Export per branch on the overview, **and** an Export on the fridge page that uses the chart's dates.

- **Backend:** `GET /api/branches/{id}/export.xlsx?from=&to=` (both dates required, whole days, both ends included). Sheets: **Summary** (one row per fridge: logger, readings, times above 5°C, minutes above, highest, last reading), **Times above 5 °C** (every excursion) and **Readings** (Logger, Branch, Fridge, Time, Temp: Summer's own sheet layout). `GET /api/fridges/{id}/export.xlsx?from=&to=` gives the same workbook for one fridge. The workbook builder lives in `export.py`.
- **Frontend:** an "Excel export" From/To bar on the overview (default: the latest week with data) and an Export button next to every branch heading. Every branch gets a heading, even when all its fridges are under "Needs attention". On the fridge page, "Export to Excel" sits next to "Inspector report" and uses the same From/To as the chart.
- **Tests:** workbook contents and period filtering; a branch without readings still lists its fridges; a fridge export holds only that fridge's readings (TL-0417's Walk-in reading stays out of Display 2); 404 / 422 / 400 for unknown IDs, missing dates and reversed dates.

**Done when:** exporting Rishon for 16–17 Sep from the overview downloads a workbook whose sheets match the app (2 excursions: 45 min and 27 h 30 min); pytest passes.

---

**End of Phase 1:** the whole happy path works in Docker. Update the README, then stop and review with the user before Phase 2.

## Phase 2: rules, constraints and extras (to plan later)

Listed so nothing is forgotten. Each one becomes its own slice, with a messy sample file and a test for its trap.

- Messy sample files covering every trap in `CLAUDE.md`, including one `.xlsx`
- `.xlsx` input (openpyxl, already added in Slice 6)
- Columns in a different order or with different header names, matched by header
- °F and day/month per logger (Haifa), plus a sanity warning for values that look like °F
- `ERR` readings stored as errors: no crash, not dropped
- The same time uploaded twice with *different* values: flagged, not silently ignored
- Gaps detected and shown; an excursion that runs into a gap reads "at least X, up to Y"
- Spike vs. excursion rule (≥2 readings in a row), so a door opening isn't an alarm
- Early warning for a steady rise below 5°C
- Excursions split by a short dip below 5°C (Rishon's sample has one at the crossing): merge them or not?
- Out-of-order rows: already sorted by design, needs a test
- Stale fridges: the overview judges a fridge on its last 7 days *with data*, so a fridge whose logger stopped sending (e.g. Tel Aviv Walk-in) still shows OK. Flag "no data for N days"
- UI to manage logger ↔ fridge assignments; hand-typed names like "tel aviv"
- Time zone and DST handling for logger times
- Phone polish
- `NOTES.md` completed to the brief, and README checked on a fresh clone
