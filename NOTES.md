# NOTES

## Time spent

- (filled in at the end)

## Decisions Summer didn't ask for, and why

- **Raw logger files in, not the Excel sheet** — the sheet is Summer's manual workaround; the logger files are the source of truth.
- **One Python service (FastAPI) holds all data logic** — parsing, rules and storage in one place is easiest to test and explain.
- **PostgreSQL 18 in Docker Compose** (switched from SQLite after Slice 2) — a real database server I know well, still zero setup (`docker compose up`), data in a volume. SQLite was measured to be enough (1 year ≈ 1.3M readings, 103 MB, 0.3 ms per fridge-week), so this is a familiarity/production-likeness choice, not a performance one.
- **Vite + React + TypeScript frontend** — four screens don't need server rendering; Vite is the smallest setup.
- **Two compose services: `api` and `web` (nginx)** — nginx serves the built app and proxies `/api`, so the browser sees a single origin.
- **Plain SQL with `psycopg` 3 + one `schema.sql`, no ORM** — a handful of tables; plain SQL is easier to read and review.
- **Recharts for charts** — React components with a built-in reference line for the 5°C limit.
- **Tailwind CSS (v4), mobile first** — switched from plain CSS after Slice 2: styles sit next to the markup, and responsive/state variants (`sm:`, `disabled:`) avoid the selector-specificity bug plain CSS already caused once.
- **Files are uploaded one at a time, each with a short form** — a file holds only time and temperature, and data belongs to a logger, so everything else is filled in by hand on upload, in the app, instead of in the Excel sheet. The form asks for the logger ID (suggested from the file name), its fridge (shown as "fridge · branch", since the fridge decides the branch) and, for a new logger, its unit and date format. Choosing a different fridge records a move from a given date. One file per upload means each file's answers are checked on their own; the cost is ~36 short forms a week, mostly pre-filled.
- **Dated logger → fridge assignments** — a logger is not a fridge (TL-0417 moved), so readings belong to loggers and fridges borrow them by date.
- **Tests run inside the API image** (`docker compose run --rm api pytest`) — reviewers need only Docker; pytest in the same requirements.txt costs a few MB. They use a separate `cool_fridges_test` database, reset before every test.
- **No column store / time-series DB** (ClickHouse, TimescaleDB) — considered for per-branch stats and rejected: ~1.3M rows a year is far below where they pay off, and ClickHouse can't enforce "no duplicate readings". If stats are needed, a daily-summary table does it in plain Postgres.
- **Exact version pins** (requirements.txt, package-lock.json) — a fresh clone builds the same thing we tested.
- **Branches and fridges live in `backend/app/seed.json`**, loaded on first start — it only lists the fridges named in the email. The loggers and who-is-where it holds are just the starting point: new loggers and moves are entered in the upload form.
- **Assignment dates are a half-open range** (start ≤ day < end) — a logger moved on a given day counts for the new fridge from that day.
- **Install date unknown → 2026-01-01** for every logger, i.e. "before any data we have".
- **Tel Aviv Walk-in has no logger after TL-0417 moved** — the email doesn't name a replacement, so the overview says "No logger assigned" instead of guessing.
- **A bad row rejects the whole file**, naming the line — no half-stored files, nothing dropped silently. `ERR` is the one exception (next point).
- **`ERR` is stored as a failed reading** (`temp_c` NULL), in any letter case — it is the logger telling us it couldn't measure, so dropping it would hide a broken logger, and guessing a value would invent data. It is counted in the upload result, marked on the chart (a marker, no made-up temperature), listed on the fridge page and report, and written as `ERR` in the Excel export. The excursion check skips it. Any *other* non-number still rejects the file.
- **Re-uploads are safe**: readings are unique per (logger, time), so the same file twice adds nothing and the upload summary says so.
- **Unit and date format are set per logger, not guessed from the file** (Haifa's TL-0231 = °F, day/month); everything is stored in °C. A `14/09` date can be guessed, but `01/10` can't.
- **A file whose numbers don't fit the logger's unit is refused**: a °C logger reading 30 °C or more, or a °F logger reading below 20 °F, means the setting is wrong. Nothing is stored, so wrong-unit data can't raise a fake alarm. (30 °C is warmer than a dead fridge in a room; 20 °F is −7 °C, colder than any fridge.)
- **°F is converted to °C at 1 decimal**, like the other loggers. A 0.1 °F step is ~0.06 °C, so rounding never moves a reading across 5 °C (41.0 °F = 5.0, 41.1 °F = 5.1).
- **Fridge page opens on the fridge's last 7 days with data**, not on today: uploads come weekly, so "today" is usually empty.
- **Date ranges are whole days, both ends included, and live in the URL** (`?from=&to=`), so a link opens the same view and the report can reuse it.
- **The chart's time axis spans the whole chosen range**, so days without data show up as empty space instead of being squeezed out.
- **A fridge only shows readings from the logger that was in it on that date**: after TL-0417 moved, the Walk-in chart stops on 16 Sep and Display 2 starts on 17 Sep.
- **"Above 5°C" means strictly above**: 5.0 °C is within the limit.
- **An excursion runs from the first reading above 5°C to the first reading back at or below it**, so a single warm reading counts as 15 minutes, not 0. The true crossing happened somewhere in those 15 minutes, so durations are accurate to one reading interval.
- **If the data stops while still above 5°C, the excursion is shown as "at least …"** and the page says it was still above at the last reading.
- **Excursions are not merged yet**: Rishon's warm-up dips to 4.9 °C for one hour, so it shows as two excursions (45 min, then 27 h 30 min). Whether a short dip should end an excursion is a question for Summer.
- **A gap is 30 minutes or more between two good readings** (one constant, `GAP_LIMIT_MINUTES`; the user's call). With 15-minute readings, a single missed reading or a single `ERR` is already a gap: any missing reading must be noted, not smoothed over by a joined line. Gaps are shown (line broken, grey band, listed) and never filled in.
- **Next to missing data, a time above 5°C is "at least X, up to Y"**: X is what the readings show, and Y stretches to the last good reading before and the first one after the missing stretch. The API gives both (`duration_minutes`, `max_duration_minutes`); the report's total is the same "at least … up to …".
- **A gap splits a time above 5°C into two** (the user's call): above before and after a gap is listed twice, each "up to" across the gap. We only join what we saw, like the no-merge rule above. Since one `ERR` is a gap, an `ERR` inside a warm stretch splits it too.
- **"Needs attention" is an extra, not a move**: problem fridges are repeated at the top, and every fridge also stays under its branch, so a branch's list is always complete.
- **The overview judges each fridge on its last 7 days with data** (the same days its fridge page opens on); a fridge with no readings is shown as "No readings yet", not as OK.
- **The inspector report is a print-friendly web page, not a generated PDF**: the browser's "Save as PDF" makes the file, so no PDF library and nothing to install. Navigation and buttons are hidden when printing.
- **The report states its own rules**: the limit, how start/end are measured, that times are the logger's local time, how many readings it covers, and when it was generated, so the inspector doesn't have to trust the app blindly.
- **The report has a fixed maximum width (700px)** so the chart fits an A4 page and doesn't re-size mid-print.
- **Excel export per branch, for any dates** — Summer works in Excel today, so she gets a workbook per branch: a summary per fridge, every time above 5°C, and the readings in her own sheet's columns (Logger, Branch, Fridge, Time, Temp), already sorted, deduplicated and on the right fridge. Real date cells, frozen headers and filters, so it works like a normal sheet.
- **The export is built in the backend with openpyxl**, the same library that will read `.xlsx` uploads, so the rules live in one place and the browser downloads a finished file.
- **Two ways to export**: per branch on the overview (its own From/To, which only chooses what goes into the file and doesn't change the cards), and per fridge on the fridge page, using the chart's dates, so the file holds exactly what's on screen.
- **The export's "generated" time is in UTC**: the server clock in Docker is UTC, and saying so is safer than guessing a time zone. Reading times stay the logger's local time.
- **Strict column names**: a file needs exactly one `time` and one `temperature` column in its first row (any order or case, other columns ignored); other names, or a name used twice, are refused with a message giving the required names and the ones found. Renaming a header takes seconds, while guessing could silently store the wrong column. The Upload page lists these rules before anything is uploaded. Whether to accept more names is a question for Summer (below).
- **A row repeated inside one file is stored once** (Jerusalem's 06:15 twice): the same (logger, time) rule as re-uploads, so the upload says e.g. "665 readings, 664 new".
- **A single reading above 5°C is a "brief spike", not an alarm** (the door-opening case); 2 readings in a row (~30 min) is an excursion (one constant, `MIN_EXCURSION_READINGS`). Spikes are listed on the fridge page, in the report and counted in the Excel summary, but don't make a fridge a problem on the overview.
- **A single reading only counts as a spike if we saw it rise and recover**: a good reading at or below 5°C just before and just after, with nothing missing. Next to a gap or `ERR`, or at the very start or end of the data shown, we can't tell it recovered (or how long it had been warm), so for safety it counts as an excursion.
- **No early warning below 5°C**: the inspector's question is about above 5°C, and warnings below it would be noise. With weekly uploads it couldn't prevent a loss anyway.
- **Same time, different values isn't flagged**: the sample data has no such case (Jerusalem's duplicate is identical); if it happens, the first value stored is kept.
- **Times stay the logger's own clock**: no time-zone or summer-time handling. It's simple, and good enough for one country.
- **Excursions split by a short dip aren't merged**: Rishon's warm-up shows as two (45 min, then 27 h 30 min) because it really was at or below 5°C for an hour in between. The inspector's question is literal.
- **A separate orange "Missing data" section**: a fridge whose last good reading is more than 1 day behind the newest data in the app, no logger assigned, or no readings at all. A logger that stopped sending is a problem Summer can't see today ("I never know if the logger died"). It's measured against the newest uploaded data, not today, because files arrive weekly. A branch whose file hasn't arrived yet also shows here until it does: that is true, and worth seeing. Like Needs attention it's an extra: the fridges stay under their branch, and a fridge can be both above 5°C and missing data.
- **Only `ERR` readings is not "OK"**: with no temperature to judge, the card says so in orange (no data since the last good reading) instead of a green tick.
- **`.xlsx` uploads follow exactly the CSV rules**: the first sheet only, the same `time` / `temperature` headers (any order or case), the logger's unit and date order, `ERR` handling. One reader turns either format into rows, then one loop applies the rules, so the formats can't drift apart. The file's extension decides how it is read.
- **Excel date cells are taken as they are; text dates follow the logger's date order**: a real date cell has no day/month question, but `14/09/2026` typed as text does. Errors say "Row 3" for Excel (as Excel numbers its rows) and "Line 3" for CSV.
- **Messy sample files are invented, one per trap** (`sample-data/messy/`), so each trap can be seen by uploading them. They are a separate set for an empty database (the user's call): they keep the email's dates (14 Sep), and since the first stored reading wins, Jerusalem's gap would never show if the clean TL-0512 file went in first. Rishon's week is in the set too, as the `.xlsx` file, so the set is complete on its own.
- **A small isometric fridge icon on each overview card**, tinted by status (red / green / grey), whose door opens on hover or tap: a little personality for the overview only (not the report), drawn as plain SVG (`FridgeIcon.tsx`, no library or image files). The status text stays the main thing on the card; the icon only repeats it. The background is a faint isometric grid with a few faint fridges, ice cubes and snowflakes in the same style (`frontend/src/art/`), and the header has a blue gradient, light snowflakes and the same fridge as a logo. All of it is hidden when printing, so the inspector report stays plain.
- **Recharts adds ~200 kB (gzipped) to the page**: accepted for now; splitting the bundle isn't worth it for four screens.
- **Sample data is generated by a committed script** (`sample-data/generate_clean.py`), so it's reproducible and shows exactly what was planted.

## Questions for Summer before going live

- What logger is in the Tel Aviv Walk-in now that TL-0417 moved to Display 2 — or is it unmonitored?
- Is a logger fixed to one fridge for good, or do loggers move between fridges (like TL-0417 did)? If they never move, the upload form only needs the logger ID, and the "In this fridge since" date can go.
- What time on 17 Sep was TL-0417 moved? Readings from that morning could belong to either fridge.
- Column names: should they stay fixed, or should the app accept many names? Today a file needs a `time` and a `temperature` column (any order or case), and anything else is refused until the header is renamed. If fixed, which names do your loggers actually write (we only saw `time` / `temperature` in our own samples)? If flexible, which other names should count (e.g. `Date/Time`, `Temp`, `Temp (°C)`)? Every accepted name is a guess the app makes for you, so we'd list them explicitly rather than match loosely.
- The full list of the 12 branches, their fridges and logger numbers (we only know the ones in your email).

## Not done / one more hour

- (filled in at the end)

## Working with AI tools

- The AI first said logger files were "almost certainly CSV"; I pushed back that they're likely Excel exports, so the app accepts both.
