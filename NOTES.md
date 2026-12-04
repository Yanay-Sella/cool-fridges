# NOTES

## Time spent

- (filled in at the end)

## Decisions Summer didn't ask for, and why

- **Raw logger files in, not the Excel sheet** — the sheet is Summer's manual workaround; the logger files are the source of truth.
- **One Python service (FastAPI) holds all data logic** — parsing, rules and storage in one place is easiest to test and explain.
- **SQLite in a Docker volume** — no accounts or servers to set up, and data survives restarts.
- **Vite + React + TypeScript frontend** — four screens don't need server rendering; Vite is the smallest setup.
- **Two compose services: `api` and `web` (nginx)** — nginx serves the built app and proxies `/api`, so the browser sees a single origin.
- **Plain `sqlite3` + one `schema.sql`, no ORM** — a handful of tables; plain SQL is easier to read and review.
- **Recharts for charts** — React components with a built-in reference line for the 5°C limit.
- **Plain CSS, mobile first** — few screens, no build-time styling tool needed.
- **Logger ID comes from the file name** — the files only hold time and temperature; a clear error if it's missing.
- **Dated logger → fridge assignments** — a logger is not a fridge (TL-0417 moved), so readings belong to loggers and fridges borrow them by date.
- **Tests run inside the API image** (`docker compose run --rm api pytest`) — reviewers need only Docker; pytest in the same requirements.txt costs a few MB.
- **Exact version pins** (requirements.txt, package-lock.json) — a fresh clone builds the same thing we tested.
- **Setup (branches, fridges, loggers, who-is-where) lives in `backend/app/seed.json`**, loaded on first start — no admin screens yet; it only lists the fridges named in the email.
- **Assignment dates are a half-open range** (start ≤ day < end) — a logger moved on a given day counts for the new fridge from that day.
- **Install date unknown → 2026-01-01** for every logger, i.e. "before any data we have".
- **Tel Aviv Walk-in has no logger after TL-0417 moved** — the email doesn't name a replacement, so the overview says "No logger assigned" instead of guessing.

## Questions for Summer before going live

- What logger is in the Tel Aviv Walk-in now that TL-0417 moved to Display 2 — or is it unmonitored?
- What time on 17 Sep was TL-0417 moved? Readings from that morning could belong to either fridge.
- The full list of the 12 branches, their fridges and logger numbers (we only know the ones in your email).

## Not done / one more hour

- (filled in at the end)

## Working with AI tools

- The AI first said logger files were "almost certainly CSV"; I pushed back that they're likely Excel exports, so the app accepts both.
