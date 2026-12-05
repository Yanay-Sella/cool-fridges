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
- **Stack:** PLAN.md decisions D1–D7 all confirmed with their defaults (Vite + React + TS, api + nginx web services, Recharts). **Database is PostgreSQL 18** (the user changed D3 from SQLite: they know Postgres well). **Styling is Tailwind v4** (the user changed D5 from plain CSS): use utility classes, no new CSS files.
- **Backend:** one Python service (FastAPI) holding *all* data logic: parsing, rules, storage, API. No calculation microservice. Its architecture ideas go in a "how this would grow" section of NOTES instead.
- **Storage:** PostgreSQL 18 in the `db` compose service, data in the `pg-data` volume. Plain SQL via `psycopg` 3, no ORM, no migrations tool (schema.sql is `CREATE TABLE IF NOT EXISTS`; changing an existing table means `docker compose down -v`). No column store or TimescaleDB: considered and rejected as overkill (see NOTES).
- **Running:** `docker compose up`, with a native-run fallback in the README.
- **Input:** raw logger files, not Summer's Excel sheet. Accept **both CSV and .xlsx**.
- **Logger ID from the file name** (a clear error if it's missing) and **dated logger→fridge assignments** (handles the TL-0417 move and "fridge has no logger").
- **Output:** a phone-first website: an overview (fridge cards grouped by branch, problems on top), a fridge page (chart with the 5°C line, a list of excursions, gaps marked) and a printable inspector report. An Excel export is optional and low priority.

Proposed but **not yet confirmed**, so check with the user before building on them:
- Unit and date format are **set per logger** (Haifa = °F, day/month), with a sanity warning as a backup.
- **Problem rule:** above 5°C for ≥2 readings in a row (~30 min) counts as an excursion; a single reading is a "brief spike", shown but not alarmed. Optionally an early warning for a steady rise below 5°C.
- Gaps are shown, not filled. An excursion that runs into a gap reads "at least X, up to Y".
- Remove duplicates by (logger, timestamp). The same time with different values gets flagged, not picked.
- `ERR` is stored as an error reading, so it can explain a gap.
- Out of scope: logins and accounts, live SMS or email alerts (mention in NOTES as the real fix), editing readings.

## Current state

_Last updated: 2026-12-04, after Slice 3 (uncommitted local edits on top of `eb9f523`). Keep this section current; see "How to work here"._

**Progress against `PLAN.md`:** Slices 0–3 are done; **next is Slice 4** (excursions and overview status). The build order lives in `PLAN.md`: vertical slices, then the messy-data rules (Phase 2). Work one slice at a time and run its "Done when" checks.

**What works now**
- `docker compose up --build` → http://localhost:8080. Services: `db` (Postgres 18, host port **5433** because the user's Mac runs its own Postgres on 5432), `api` (FastAPI, :8000, waits for `db` to be healthy) and `web` (nginx serving the Vite build, proxying `/api`). psql: `docker compose exec db psql -U cool -d cool_fridges`.
- Overview page (`/`): fridge cards grouped by branch, with today's logger or "No logger assigned". Each card links to its fridge page.
- Fridge page (`/fridges/:id?from=&to=`): Recharts line chart with a dashed 5°C line, x ticks at each midnight, and From/To date inputs that write to the URL. With no dates, the API picks the fridge's last 7 days with data and returns the `from`/`to` it used. Gaps are still drawn as a joined line (Phase 2).
- Upload page (`/upload`): multi-file CSV upload, one result per file.
- API: `GET /api/health`, `GET /api/fridges`, `GET /api/fridges/{id}/readings?from=&to=` (whole days, both ends included; returns `{fridge, from, to, readings[{ts, temp_c, logger_id}]}`, readings joined through `logger_assignments` by date, `ORDER BY ts`), `POST /api/uploads`.
- Tables: `branches`, `fridges`, `loggers` (unit, date_order), `logger_assignments` (half-open date ranges), `uploads`, `readings` (PRIMARY KEY logger_id+ts, `ts` is `timestamp` without time zone = logger local time).
- Seed (`backend/app/seed.json`, loaded once into an empty DB): only the fridges in the email. TL-0417 moves Walk-in → Display 2 on 2026-09-17, and the Walk-in has no logger after that.
- Sample data: `sample-data/clean/` (made by `sample-data/generate_clean.py`): a week (14–20 Sep 2026) for TL-0512, TL-0417 and TL-0388. Rishon (TL-0388) warms past 5°C: a short run at 10:15–10:45 on 16 Sep, then a long one until 17 Sep 15:15.
- Uploads of Haifa's TL-0231 (°F, day/month) are **refused on purpose** until Phase 2. A bad row rejects the whole file and names the line.

**Code map**
- `backend/app/main.py`: routes. `db.py`: connection (`DATABASE_URL`, autocommit + `dict_row`; group writes in `with conn.transaction()`), schema, seed; routes get a per-request connection via `Depends(db.get_conn)`. SQL uses `%s` placeholders. `parsing.py`: file name → logger ID, CSV → readings. `UploadError` messages are shown to Summer as-is, so word them for her.
- `backend/tests/`: pytest. The `client` fixture in `conftest.py` points `DATABASE_URL` at the `cool_fridges_test` database, drops and recreates its `public` schema, then seeds it, so each test starts clean.
- `frontend/src/App.tsx`: header, nav and routes. Pages are in `frontend/src/pages/`. Styling is Tailwind utility classes; the brand colour is `bg-brand` (`@theme` in `styles.css`).

**How to check things**
- Backend tests: `docker compose run --rm api pytest` (starts `db` automatically). The local Python is 3.9, which is too old, so tests run in Docker.
- Frontend: `cd frontend && npm run build` (includes the `tsc` type check).
- UI checks: drive the real page with `playwright-core` and the installed Chrome, from a scratchpad folder (not a project dependency). Headless Chrome CLI screenshots lay out at a 500px minimum, so use Playwright for phone widths.
- Pinned versions: requirements.txt holds exact pins, and package-lock.json pins the frontend. When adding a Python package, pin the installed version (`pip show <pkg>` in the container).

**Repo / git**
- Remote: `origin` = github.com/Yanay-Sella/cool-fridges, with `main` tracking `origin/main`.
- **The user owns git.** Claude never commits or pushes; it leaves changes as local edits and suggests a commit message.

**Candidates for NOTES.md's AI section** (pick one at the end)
- The AI said logger files were "almost certainly CSV"; the user pushed back (likely Excel), which led to accepting both.
- The AI's CSS for upload results had a specificity bug (green/red borders were black). It was caught in a Playwright screenshot and fixed in the Slice 2 commit (`4a5729d`).
- The user overrode the AI's default of plain CSS with Tailwind (commit `ed8fdd3`).
- The AI's first fridge chart used Recharts' automatic time ticks: day labels repeated ("Tue 15 Sept" twice) and sat at random hours. A Playwright screenshot caught it, and the fix was explicit midnight ticks (Slice 3, `Fridge.tsx`).
- When the user said "we mainly care about column stats per branch", the AI recommended TimescaleDB. The user asked "is this columnar thing even a good idea, or am I making stuff up?", and the AI then admitted it was overkill: ~1.3M rows a year, and ClickHouse can't enforce unique readings. It was dropped for plain Postgres. Lesson: the AI followed the user's framing instead of first checking the need (the benchmark it ran showed none).

## How to work here

- Keep it simple: a few well-explained decisions over many features. Every choice must be defendable in the follow-up interview.
- When a decision is made, add it to NOTES.md with a one-line reason.
- When the user rejects or corrects an AI suggestion, or a check catches an AI mistake, add it to the AI-section candidates under "Current state".
- **Never run `git commit` or `git push`** (or anything else that rewrites history). The user commits and pushes. At the end of a change, leave it as local edits and suggest a short, honest commit message. The history is part of the submission.
- **Update this file with every change**, as part of the same local edits: refresh "Current state" (the date, commit, what works, the next step) and "Decisions so far". The user switches chats often, and this file is the shared context between them.
