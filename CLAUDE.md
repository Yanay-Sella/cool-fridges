# CLAUDE.md

Context for Claude Code sessions in this repo. It is committed on purpose: the assignment asks for the tool instructions and planning notes to be in the repo.

## The project

**cool-fridges** is a small web app for Squanchy Bakery, a chain of 12 branches. Every branch has a few fridges, and each fridge has a temperature logger clipped inside. Today Summer, the head of operations, gets the logger files by email each week, pastes them into one Excel sheet and hunts for problems by hand. That takes most of her Sunday, and she still misses things.

The app replaces that: **upload the raw logger files → a phone-friendly dashboard showing which fridges are in trouble → an inspector-ready report per fridge** that answers the Ministry of Health question: *"When did this fridge go above 5°C, and for how long?"*

## The task

A take-home assignment from Triolla. The full brief is `Triolla-take-home-assignment.pdf` in the repo root. It is gitignored, a local copy for reference only, so read it when you need the details.

- Summer's email is the whole spec. She can't be reached, so where it leaves something open, **make a reasonable call and write it down** in NOTES.md.
- **Hard constraint:** it must run on a laptop by following the README, with no accounts and no paid services, and no deployment.
- The 16-row table in the email is the only data. We invent more, in whatever shape we think the logger files have.
- Time limit: about 48 hours. A partial submission with clear explanations beats many half-done features.
- Submit a public GitHub repo with:
  - `README.md`: from clone to running in a few minutes.
  - `NOTES.md`, as short bullets covering: time spent; decisions Summer didn't ask for and why; questions for Summer before going live; what's not done and what one more hour would add; one thing the AI tools got wrong or I rejected, how I caught it, and where it shows in the repo (a commit, a test, a note).
- **Submit the repo as actually worked in.** Messy history is fine: commit as you go, and don't squash or clean up.

## Traps hidden in the sample data

Each "messy thing" in the email has a row planted in the sample table. These are our interpretations:

| In the sample | Meaning |
|---|---|
| Haifa `38.3`, `39.0`, dates like `14/09/2026` | The old logger records **Fahrenheit** and **day/month** dates. Read as Celsius, it looks like a fake emergency. |
| Haifa `ERR` | A failed reading. Don't crash, and don't silently drop it. |
| Tel Aviv Walk-in `4.1 → 9.4 → 4.3` | A single spike that recovers is a **door opening**. It's fine, so no alarm. |
| Rishon cream cakes `4.6 → 5.4 → 6.3 → 7.1` | A **slow warm-up**: the real problem the app must catch. |
| Jerusalem `06:15 → 08:30` | A **gap**: no data, so don't fill it in. It makes "for how long" uncertain. |
| Jerusalem 06:15 appears twice | A **duplicate**. Re-uploading a file must not count readings twice. |
| Tel Aviv 05:45 listed after 06:30 | Rows are **out of order**. Sort before analysing. |
| TL-0417 moves from Walk-in to "Display 2", typed as "tel aviv" | **A logger is not a fridge**: track which logger was in which fridge on which dates. Hand-typed names are unreliable. |

Other points from the brief:
- Logger files contain **only time and temperature**. The logger, branch and fridge must come from somewhere else.
- Columns move around between branches.
- "About 3,000 rows a week" doesn't match 15-minute readings × ~36 loggers (~24k a week). Design for ~25k a week and ask Summer.
- Weekly uploads can't prevent the next Rishon loss, so say so honestly in NOTES.

## Decisions so far

Agreed with the user:
- **Stack:** `plans/phase-1.md` decisions D1–D7 all confirmed with their defaults (Vite + React + TS, api + nginx web services, Recharts). **Database is PostgreSQL 18** (the user changed D3 from SQLite: they know Postgres well). **Styling is Tailwind v4** (the user changed D5 from plain CSS): use utility classes, no new CSS files.
- **Backend:** one Python service (FastAPI) holding *all* data logic: parsing, rules, storage, API. No calculation microservice. Its architecture ideas go in a "how this would grow" section of NOTES instead.
- **Storage:** PostgreSQL 18 in the `db` compose service, data in the `pg-data` volume. Plain SQL via `psycopg` 3, no ORM, no migrations tool (schema.sql is `CREATE TABLE IF NOT EXISTS`; changing an existing table means `docker compose down -v`). No column store or TimescaleDB: considered and rejected as overkill (see NOTES).
- **Running:** `docker compose up`, with a native-run fallback in the README.
- **Input:** raw logger files, not Summer's Excel sheet. Accept **both CSV and .xlsx**.
- **Dated logger→fridge assignments** (handles the TL-0417 move and "fridge has no logger"). Readings belong to a logger; the fridge comes through `logger_assignments`.
- **Upload one file at a time, with a form (the user's call, 2026-12-05, planned as P2-8 in `plans/phase-2.md`, not built yet):** logger ID (suggested from the file name, editable), fridge shown as "{fridge} · {branch}" (the fridge decides the branch), an optional "in this fridge since" date when the fridge differs from the current one (records a move), and unit/date format for a new logger. Replaces "logger ID from the file name, error if missing" and multi-file upload. Whether a logger is fixed to one fridge is a question for Summer.
- **Output:** a phone-first website: an overview (fridge cards grouped by branch, problems on top), a fridge page (chart with the 5°C line, a list of excursions, gaps marked) and a printable inspector report. **Excel export** (the user made it a requirement after Slice 5): openpyxl in the backend, three sheets; per branch from the overview (own From/To) and per fridge from the fridge page (the chart's dates).

Phase 2 (messy data), **confirmed by the user on 2026-12-05**; details per slice are in `plans/phase-2.md`:
- Unit and date format are **set per logger** (Haifa = °F, day/month); values are stored in °C. A file whose values don't fit the logger's unit is rejected (a backup to the setting).
- `ERR` is stored as an error reading (`temp_c` NULL), not dropped, and counts as missing data.
- **Gaps:** **30 min or more** between good readings (the user changed it from "more than 30" after P2-3: one missed reading or one ERR must be noted); shown, never filled. An excursion next to a gap (or ERR) reads "at least X, up to Y". **A gap splits a run above 5°C into two excursions** (the user's call, P2-3), so a single ERR inside a run splits it too.
- **Problem rule:** ≥2 readings in a row above 5°C is an excursion; a single one is a "brief spike", shown but not alarmed (unless it touches a gap). A single one at the very start or end of the data shown also counts (we can't see it rise or recover).
- **`.xlsx` uploads** with the same rules as CSV.
- **Strict headers (user's call):** `time` and `temperature` are required (any order or case, extra columns ignored); other names are rejected, and the Upload page states the requirement up front.
- **Not building (user's calls):** flagging same-time-different-value conflicts (no example in the data; the first value is kept), an early warning below 5°C (noise: the question is about above 5°C), time zones / DST (the logger's clock is fine).
- **Missing data (P2-7):** an orange "Missing data" overview section (an extra, like Needs attention) for fridges that are stale (last good reading > **1 day** behind the newest data in the app; the user changed it from 2 days: missing data is missing data, even if a branch's file just hasn't arrived, so no question for Summer about it), have no logger, or have no readings.
- **Messy sample files:** every Phase 2 slice adds its trap to `sample-data/messy/` (via `sample-data/generate_messy.py`) and uploads it in its Done-when check. They are a **separate set for an empty database** (the user's call, P2-3): same week (14 Sep) and some of the same loggers as `clean/`, and the first stored reading wins.
- **Excursions split by a short dip are not merged** (the user's call).
- **Look (user's call, 2026-12-05):** overview cards get an isometric duotone fridge icon (two frames, door opens on hover/tap; no temperature inside it, since the last reading can contradict a red fridge), and the page a faint isometric-grid background with faint fridges, ice cubes and snowflakes; the header has a gradient, light snowflakes and the fridge as a logo (door opens on hover). Not too busy, and nothing decorative in print. Built in the `worktree-fridge-icons` worktree, merged into main.
- Out of scope: logins and accounts, live SMS or email alerts (mention in NOTES as the real fix), editing readings.

## Current state

_Last updated: 2026-12-05. Slices 0–6, the Phase 2 plan, P2-1 … P2-6 and the fridge icons are committed on `main` (latest `871df1f`); P2-7 and the P2-8 plan are uncommitted edits on `main`. Keep this section current; see "How to work here"._

**Progress against the plans** (`plans/phase-1.md`, `plans/phase-2.md`): Slices 0–6 are done (Slice 6, the Excel export, was added at the user's request), so **Phase 1 is complete**. Phase 2 is planned in `plans/phase-2.md` (P2-1 … P2-7), with every decision confirmed. **P2-1 (Haifa °F and day/month), P2-2 (`ERR` readings), P2-3 (gaps, "at least X, up to Y"), P2-4 (a door opening is not an alarm), P2-5 (`.xlsx` uploads), P2-6 (strict column names, stated up front) and P2-7 (missing data on the overview) are done, so the messy-data traps are all handled. **P2-8 (one file per upload, with a logger/fridge form) is planned but not built**: build it next. Then the "Later, if time allows" list in `plans/phase-2.md`, then NOTES.md's time spent / not done / AI sections and a README check on a fresh clone. The build order lives in `plans/`: vertical slices, then the messy-data rules (Phase 2). Work one slice at a time and run its "Done when" checks.

**What works now**
- `docker compose up --build` → http://localhost:8080. Services: `db` (Postgres 18, host port **5433** because the user's Mac runs its own Postgres on 5432), `api` (FastAPI, :8000, waits for `db` to be healthy) and `web` (nginx serving the Vite build, proxying `/api`). psql: `docker compose exec db psql -U cool -d cool_fridges`.
- Overview page (`/`, from `/api/overview`): a "Needs attention" section repeats the problem fridges on top as a shortcut (user's choice); every fridge, problem or not, also appears under its branch (branches and fridges A–Z). Under it, an orange "Missing data" section (P2-7, see below). Each card shows the status (⚠ above 5°C N times / ✓ OK, with the dates judged), orange missing-data lines, the last reading, today's logger, and links to its fridge page.
- Fridge page (`/fridges/:id?from=&to=`): Recharts line chart with a dashed 5°C line, x ticks at each midnight, and From/To date inputs that write to the URL. With no dates, the API picks the fridge's last 7 days with data and returns the `from`/`to` it used. Below the chart: "Times above 5°C" (start → end, duration, highest), also shaded on the chart. The line breaks at gaps, which are shaded grey ("no data") and listed under the chart; the report lists them too.
- Report page (`/fridges/:id/report?from=&to=`, linked from the fridge page): branch, fridge, logger(s), period, limit, reading count, a table of times above 5°C with a total, a small chart, the measuring rule and a "generated at" line. "Print / Save PDF" calls `window.print()`; the header nav and buttons have `print:hidden`. The Rishon week prints on one A4 page (checked with Playwright `page.pdf`).
- Excel export: on the overview, an "Excel export" From/To bar (default: the latest week with data) and an Export button next to every branch heading → `GET /api/branches/{id}/export.xlsx?from=&to=` (dates required). Sheets: Summary (per fridge), "Times above 5 °C", Readings (Summer's columns). The fridge page has "Export to Excel" → `GET /api/fridges/{id}/export.xlsx?from=&to=` with the chart's dates. Both use `build_workbook()` and `xlsx_response()`.
- Fridge page dates: the inputs read `from`/`to` from the URL first (falling back to the loaded data), so a quick second change doesn't reuse stale dates. That race was caught by Playwright while testing the export.
- Upload page (`/upload`): a "What a file needs" box up front (file name with logger number, `time`/`temperature` headers, time formats incl. Haifa's day/month and °F, `ERR`, re-uploads safe), then multi-file CSV and `.xlsx` upload, one result per file (readings, new, and how many were `ERR`).
- Missing data (P2-7, `overview()` in main.py, `STALE_LIMIT = timedelta(days=1)`): one query gets every fridge's last good reading (through the dated assignments); the newest of those is "now". `missing_data` is separate from `status`. Overview: an orange "Missing data" section under Needs attention (an extra; fridges stay under their branch), cards with an orange left border, the orange `missing` icon palette (red still wins for a problem) and orange ⚠ lines ("No data since …", "No logger assigned", "No readings yet"). After uploading `clean/`, Tel Aviv Walk-in (stale + no logger) and Haifa (no readings) are listed there.
- Strict headers (P2-6, `parse_logger_file`): the first row must have exactly one `time` and one `temperature` (any order/case, extra columns ignored); otherwise the error gives the required names and the headers found, in their original spelling. A row repeated inside one file is stored once (`ON CONFLICT DO NOTHING`, `rows_added` is lower than `rows_read`).
- `.xlsx` uploads (P2-5, `parsing.py`): `read_csv_rows()` / `read_xlsx_rows()` turn a file into `(where, cells)` rows (header first, blank rows skipped; `where` is "Line N" for CSV, "Row N" for Excel), and `parse_logger_file(content, filename, logger_id, unit, date_order)` applies the one set of rules to both. The extension `.xlsx` picks the Excel reader (first sheet, `read_only`, `data_only`). Excel date cells are used as-is; text dates follow the logger's date order; number and text temperatures both work. A non-workbook named `.xlsx` gets "Can't open this file as an Excel workbook (.xlsx)."
- `ERR` readings (P2-2): a temperature cell of `ERR` (any case) is stored with `temp_c` NULL (the column is nullable; old DBs need `docker compose down -v`). The upload result has `error_readings`. `find_excursions` skips them. The chart draws an amber dotted "ERR" marker at each one (the line joins across a single one: it isn't a gap); the fridge page and report list them ("1 failed reading … Mon 14 Sept, 06:30", first 10 then "and N more"); the overview's last reading can read "failed (ERR)"; the Excel Summary has a "Failed readings (ERR)" column and the Readings sheet writes `ERR`. A fridge with no good readings in its 7 days is `no_data`, not OK (P2-7).
- API: `GET /api/health`, `GET /api/fridges`, `GET /api/fridges/{id}/readings?from=&to=` (whole days, both ends included; returns `{fridge, from, to, readings[{ts, temp_c, logger_id}], gap_limit_minutes, gaps[{start, end, minutes}]}`, readings joined through `logger_assignments` by date, `ORDER BY ts`), `GET /api/fridges/{id}/excursions?from=&to=` (`{fridge, from, to, limit_c, excursions[{start, end, duration_minutes, max_duration_minutes, max_temp, ended}], min_excursion_readings, brief_spikes[same shape]}`), `GET /api/overview` (flat list, problem → ok → no_data, each with `status`, `excursions` count, `last_reading`, `last_good_reading_ts`, `missing_data` [`stale` / `no_logger` / `no_readings`], `from`/`to`), `POST /api/uploads` (per file: `ok`, `logger_id`, `rows_read`, `rows_added`, `error_readings`, or `error`). `temp_c` is null for `ERR` readings everywhere.
- Excursion rule (`backend/app/excursions.py`, `LIMIT_C = 5.0`): a run of readings strictly above 5°C, ending at the first reading back at or below it (`ended: false` if the data stops first). Rishon's sample gives two: 16 Sep 10:15→11:00 (45 min) and 16 Sep 12:00→17 Sep 15:30 (27 h 30 min, max 9.2). Not merged across short dips yet (Phase 2).
- Gaps and uncertainty (P2-3, `excursions.py`): `GAP_LIMIT_MINUTES = 30`, compared with `>=`; `find_gaps()` returns `{start, end, minutes}` between good readings (ERR = missing, so Haifa's one ERR is a 06:15 → 06:45 gap). `/readings` also returns `gaps` and `gap_limit_minutes`. Excursions have `max_duration_minutes`: equal to `duration_minutes` when nothing is missing around them, larger when a gap or ERR touches an edge (end = last reading seen above; the max runs from the last good reading before to the first good reading after), `null` when no end was seen (`ended: false`). A gap splits a run. Frontend: `formatExcursionDuration(min, max)` in `format.ts` gives "45 min" / "at least X" / "at least X, up to Y" (fridge page, report rows and total). Excel "Times above" has an "Up to minutes (data missing)" column, and the Summary has a line explaining gaps (its table header is now on row 6).
- Brief spikes (P2-4, `excursions.py`): `MIN_EXCURSION_READINGS = 2`. `scan_runs_above()` does the one scan and marks each run brief or not; `find_excursions()` returns the ones that count, `find_brief_spikes()` the rest (same shape as excursions). A run is a brief spike only if it has fewer than 2 readings *and* a good reading at or below 5°C directly before and after with nothing missing. `/excursions` also returns `brief_spikes` and `min_excursion_readings`; the overview counts only excursions. Fridge page: "Brief spikes (not counted)" list, and "✓ None that count" instead of "Never above 5°C" when there are spikes; the report has the same, plus the rule in its footer. Excel Summary has a "Brief spikes (not counted)" column (before "Last reading"); spikes are not in the "Times above" sheet.
- Tables: `branches`, `fridges`, `loggers` (unit, date_order), `logger_assignments` (half-open date ranges), `uploads`, `readings` (PRIMARY KEY logger_id+ts, `ts` is `timestamp` without time zone = logger local time).
- Seed (`backend/app/seed.json`, loaded once into an empty DB): only the fridges in the email. TL-0417 moves Walk-in → Display 2 on 2026-09-17, and the Walk-in has no logger after that.
- Sample data: `sample-data/clean/` (made by `sample-data/generate_clean.py`): a week (14–20 Sep 2026) for TL-0512, TL-0417 and TL-0388. Rishon (TL-0388) warms past 5°C: a short run at 10:15–10:45 on 16 Sep, then a long one until 17 Sep 15:15.
- Per-logger unit and date format (P2-1): `DMY` loggers are read as `14/09/2026 06:00`, `YMD` as ISO; `F` values are converted to °C (1 decimal) before storing. A °C file with readings ≥ 30 or a °F file with readings < 20 is refused, naming the logger (`MAX_PLAUSIBLE_C` / `MIN_PLAUSIBLE_F` in `parsing.py`). A bad row rejects the whole file and names the line.
- Messy sample data: `sample-data/messy/` (made by `sample-data/generate_messy.py`). So far: Haifa's TL-0231, a week in °F with day/month dates (~38.5 °F → ~3.6 °C) and one `ERR` at 14 Sep 06:30; Jerusalem's TL-0512, a normal week with no readings from 06:15 to 08:30 on 14 Sep; Tel Aviv's TL-0417 with `temperature,time` headers, the 05:45 row after 06:30, and the door spike 4.1 → 9.4 → 4.3 at 08:00–08:30 on 14 Sep (Walk-in); 06:15 listed twice in Jerusalem's file (P2-6); Rishon's TL-0388 as `.xlsx` (date cells, the same readings as its clean CSV, made with `warmup_offset` imported from `generate_clean.py`). The generators need openpyxl locally (the user's Mac has it); the `.xlsx` bytes differ per run (save time), the data doesn't.

**Code map**
- `backend/app/main.py`: routes. `db.py`: connection (`DATABASE_URL`, autocommit + `dict_row`; group writes in `with conn.transaction()`), schema, seed; routes get a per-request connection via `Depends(db.get_conn)`. SQL uses `%s` placeholders. `fridge_with_readings()` in main.py is the one "fridge's readings in a date range (default: last 7 days with data)" query, used by the readings, excursions and overview endpoints. `excursions.py`: the excursion detector. `export.py`: the branch workbook (openpyxl). `parsing.py`: file name → logger ID, CSV or `.xlsx` → °C readings (`parse_logger_file(content, filename, logger_id, unit, date_order)`, incl. the unit sanity check). `UploadError` messages are shown to Summer as-is, so word them for her.
- `backend/tests/`: pytest. The `client` fixture in `conftest.py` points `DATABASE_URL` at the `cool_fridges_test` database, drops and recreates its `public` schema, then seeds it, so each test starts clean.
- `frontend/src/App.tsx`: header, nav and routes. Pages are in `frontend/src/pages/`. Shared by the Fridge and Report pages: `api.ts` (types + `loadFridge()`, which fetches readings and excursions together), `format.ts` (date/duration formatting), `TemperatureChart.tsx` (the Recharts chart: day ticks, 5°C line, shaded excursions). `FridgeIcon.tsx`: the isometric fridge on overview cards and in the header logo (plain SVG, a duotone `palette` per status plus `logo`, no number inside; the door opens via the parent's `group-hover`/`group-active`). `art/`: `background.svg` (page background tile) and `header-snow.svg` (header snowflakes), static SVGs. Styling is Tailwind utility classes; the brand colour is `bg-brand` (`@theme` in `styles.css`), which also holds the body's faint isometric-grid background (off in print).

**How to check things**
- Backend tests: `docker compose run --rm --build api pytest` (starts `db` automatically). From a git worktree, don't use compose's default project (its ports clash with the main stack): build the image (`docker build -t cool-fridges-api-<name> backend`) and run it on the main stack's network (`docker run --rm --network cool-fridges_default -e DATABASE_URL=postgresql://cool:cool@db:5432/cool_fridges cool-fridges-api-<name> pytest`). For a UI check, start a second stack with `-p <name>` and an override file giving `ports: !override` (e.g. 5434 / 8001 / 8081). **Keep `--build`**: the code is baked into the image, not mounted, so without it the tests run the old code. The local Python is 3.9, which is too old, so tests run in Docker.
- Frontend: `cd frontend && npm run build` (includes the `tsc` type check).
- UI checks: drive the real page with `playwright-core` and the installed Chrome, from a scratchpad folder (not a project dependency). Headless Chrome CLI screenshots lay out at a 500px minimum, so use Playwright for phone widths.
- Pinned versions: requirements.txt holds exact pins, and package-lock.json pins the frontend. When adding a Python package, pin the installed version (`pip show <pkg>` in the container).

**Repo / git**
- Remote: `origin` = github.com/Yanay-Sella/cool-fridges, with `main` tracking `origin/main`.
- **The user owns git.** Claude never commits or pushes; it leaves changes as local edits and suggests a commit message.

**Candidates for NOTES.md's AI section** (pick one at the end)
- P2-8: the AI built dated logger→fridge assignments but left `seed.json` as the only way to fill them, so a moved or new logger meant editing the database. The user asked "Does she have to modify the DB?", which led to the upload form (P2-8 in `plans/phase-2.md`).
- P2-7: the AI's plan made a fridge stale at "more than 2 days" behind, a cushion for branches exporting at different times with no evidence for it. The user asked "why not 1?"; the AI admitted it was arbitrary and the user set 1 day: a file that hasn't arrived is missing data, and worth showing (`STALE_LIMIT` in `main.py`, `test_a_fridge_more_than_a_day_behind_the_newest_data_is_stale`).
- The AI said logger files were "almost certainly CSV"; the user pushed back (likely Excel), which led to accepting both.
- The AI's CSS for upload results had a specificity bug (green/red borders were black). It was caught in a Playwright screenshot and fixed in the Slice 2 commit (`4a5729d`).
- The user overrode the AI's default of plain CSS with Tailwind (commit `ed8fdd3`).
- The AI's plan put the PDF-style report first and an Excel export as "optional, low priority". The user asked what the printable page is even for, then made a per-branch Excel export a requirement (Slice 6 in `plans/phase-1.md`).
- The AI's first fridge chart used Recharts' automatic time ticks: day labels repeated ("Tue 15 Sept" twice) and sat at random hours. A Playwright screenshot caught it, and the fix was explicit midnight ticks (Slice 3, `Fridge.tsx`).
- When the user said "we mainly care about column stats per branch", the AI recommended TimescaleDB. The user asked "is this columnar thing even a good idea, or am I making stuff up?", and the AI then admitted it was overkill: ~1.3M rows a year, and ClickHouse can't enforce unique readings. It was dropped for plain Postgres. Lesson: the AI followed the user's framing instead of first checking the need (the benchmark it ran showed none).
- P2-1: the AI's first test run said "30 passed", but it ran the stale `api` image, so the new °F tests weren't even in it (code is baked in, not mounted). A `-k` filter that matched only 1 test gave it away; the fix is `--build` in the test command (README, CLAUDE.md).
- P2-3: the AI's plan (and its recommendation when asked) made a gap "more than 30 min", so one missed reading or one ERR was not a gap and the chart line joined across it. The user overruled it: 30 min is a gap, because any missing reading must be noted (`>=` in `excursions.py`, `test_readings_30_minutes_apart_are_a_gap`).
- P2-2: the AI's first upload message said "1 failed reading (ERR) kept and marked" even on a re-upload that added 0 rows (the old value was kept, not the ERR). The Playwright Done-when upload showed it; now it says "1 of them failed (ERR)", i.e. what the file contained.
- P2-1: the AI first stored converted °F at 2 decimals; the overview screenshot showed Haifa as "3.56 °C" next to "3.3 °C" everywhere else. Now 1 decimal, with a test that rounding never moves a reading across 5 °C.

## How to work here

- Keep it simple: a few well-explained decisions over many features. Every choice must be defendable in the follow-up interview.
- When a decision is made, add it to NOTES.md with a one-line reason.
- When the user rejects or corrects an AI suggestion, or a check catches an AI mistake, add it to the AI-section candidates under "Current state".
- **Never run `git commit` or `git push`** (or anything else that rewrites history). The user commits and pushes. At the end of a change, leave it as local edits and suggest a short, honest commit message. The history is part of the submission.
- **Update this file with every change**, as part of the same local edits: refresh "Current state" (the date, commit, what works, the next step) and "Decisions so far". The user switches chats often, and this file is the shared context between them.
