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

## Questions for Summer before going live

- (collected as we go)

## Not done / one more hour

- (filled in at the end)

## Working with AI tools

- The AI first said logger files were "almost certainly CSV"; I pushed back that they're likely Excel exports, so the app accepts both.
