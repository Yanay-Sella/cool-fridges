# NOTES

## Time spent

- Friday and Saturday coding, approximately 10 hours total.

## Decisions

### Stack

- **PostgreSQL 18 in Docker Compose**: a database I know well, and still zero setup. SQLite would have been fast enough too (a year is about 1.3M readings), so this is about familiarity, not speed.
- **Vite + React + TypeScript**: four screens don't need server rendering.
- **nginx serves the app and passes `/api` to the backend**, so the browser sees one site.
- **Plain SQL, no ORM**: a handful of tables, and plain SQL is easier to review.
- **Tests run inside the API's Docker image**, on a separate test database, so reviewers only need Docker.
- **Exact version pins**: a fresh clone builds what was tested.
- **Sample data comes from committed scripts** (`sample-data/generate_*.py`), so it's clear what was planted.
- **Recharts adds ~200 kB to the page**: fine for four screens.

### Uploading files

- **One file at a time, with a short form**: a file has only time and temperature, so the form asks which logger and which fridge. Both are filled in for you (the logger from the file name, the fridge from where that logger was last), so a normal week is just "Upload".
- **A logger is not a fridge**: readings belong to the logger, and the app remembers which fridge it was in on which days. TL-0417's move shows as the Walk-in chart ending on 16 Sep and Display 2 starting on 17 Sep.
- **That history comes only from uploads, in any order**: nothing is invented up front. Picking a different fridge records a move from a chosen day. Files may arrive out of order (after a mid-week move, both files may come together), and uploading again with another fridge fixes a wrong pick. One logger per fridge.
- **Readings from days a logger wasn't in any fridge are kept**, and the upload says so, instead of guessing a fridge.
- **Branches, fridges and loggers are the ones in the email**, with each logger's unit and date format (`backend/app/seed.json`).
- **Tel Aviv Walk-in has no logger after TL-0417 left**: the email names no replacement, so the app says "No logger assigned".
- **Strict column names**: a file needs a `time` and a `temperature` column (any order or case, extra columns ignored), and anything else is refused with a clear message. Renaming a header takes seconds, while guessing could store the wrong column. The Upload page says this up front.
- **CSV and Excel (`.xlsx`) follow the same rules**. Excel files are read from the first sheet.
- **A bad row rejects the whole file** and names the line: nothing is half-stored or silently dropped.
- **Re-uploads are safe**: a reading is unique per logger and time, so the same file twice (or a row repeated inside a file, like Jerusalem's 06:15) is stored once. If two values clash, the first one stays.

### Messy readings

- **Unit and date format are set per logger, not guessed** (Haifa is °F, day/month). `14/09` can be guessed, but `01/10` can't. Everything is stored in °C, at 1 decimal like the other loggers.
- **A file that doesn't fit its logger's unit is refused**: a °C file at 30 °C or more, or a °F file below 20 °F, means the setting is wrong, and storing it would raise fake alarms.
- **`ERR` is kept as a failed reading**: not dropped (that would hide a broken logger) and not guessed. It's marked on the chart, listed on the fridge page and report, and written as `ERR` in Excel.
- **A gap is 30 minutes or more without a good reading**, so one missed reading or one `ERR` already counts. Gaps are shown and listed, never filled in.

### Above 5°C

- **"Above 5°C" means strictly above**: 5.0 °C is fine.
- **A time above 5°C runs from the first reading above to the first one back at or below**, so it's accurate to one reading (15 minutes).
- **One reading above 5°C on its own is a "brief spike"** (a door opening): it's listed, but no alarm. Two in a row (~30 minutes) count.
- **Next to missing data, the length reads "at least X, up to Y"**: X is what we saw, and Y includes the missing stretch. If the data ends while still above, it reads "at least X".
- **No early warning below 5°C**: it would be noise, and weekly uploads couldn't prevent a loss anyway.

### Screens and exports

- **Every view opens on the fridge's last 7 days with data**, not today: files come weekly, so today is usually empty.
- **Dates are whole days and live in the URL**, so a link opens the same view.
- **"Needs attention" and "Missing data" on the overview are extras**: those fridges are repeated on top, and every fridge also stays under its branch.
- **"Missing data" lists fridges with no logger, no readings, or no good reading for over a day** before the newest data in the app (not today, since files come weekly). It answers "I never know if the logger died". A branch whose file is late shows up too, which is true.
- **The inspector report is a printable web page**: the browser's "Save as PDF" makes the file.
- **Excel export, per branch or per fridge**: Summer works in Excel, so she gets a summary per fridge, every time above 5°C, and the readings in her own columns, already cleaned up and on the right fridge. The "generated" time is UTC (the server's clock).

## Questions for Summer before going live

- How often do loggers move between fridges? Today you pick the fridge on every upload. If loggers rarely move, that's an extra step each week for nothing. Would you prefer a separate page where you set which logger is in which fridge, and record a move there when it happens? Uploads would then only need the file.
- When exactly did TL-0417 move? We only know it was in the Walk-in on 14 Sep and in Display 2 on 17 Sep, so we used 17 Sep.
- When a logger moves, is its file downloaded at the move or at the end of the week? A file that spans a move needs the "in this fridge since" date.
- Which column names do your loggers write? Today a file needs `time` and `temperature`. Should others count (`Temp`, `Date/Time`, …)? We'd list them rather than guess.
- The full list of branches, fridges and logger numbers (we only know the ones in your email).
- How much data is there, and how will it grow? Your sheet is about 3,000 rows a week, but one reading every 15 minutes from 12 branches with about 3 fridges each comes to about 24,000. Do the loggers save less often, or does only part of each file reach the sheet? It's important for me to know how the data will grow: more branches, fridges, readings more often, or loggers that send readings live. That decides whether the app keeps up as it is. Today it's built for about 25,000 readings a week (about 1.3 million a year), which it handles easily.

## Not done

- **No live alerts, and this is the real gap.** With weekly files, the app finds a warm-up like Rishon's days after the cakes are lost. It makes the inspector's question quick to answer, but it can't prevent the next loss. That needs loggers that send readings as they happen (or at least a daily upload), plus an SMS or email at the first time above 5°C.
- **No logins**: anyone who can open the site can upload. Fine on a laptop, needed before going live.
- **No undo for an upload.** Picking the wrong fridge is fixed by uploading again with the right one, but a file uploaded under the wrong logger number stays. The unit check catches most mix-ups, but removing one still means going into the database (see below). A logger's unit and date format can't be changed in the app once set, either.
- **A logger's first file that spans a move takes two uploads** (one per fridge), and so does a file with two moves in it.
- **No database migrations**: a change to the tables means emptying the database and uploading again. That's fine for this demo, but a real install needs a migration tool before the first change.
- **Left out on purpose**: two different values for the same logger and time aren't flagged (the first one is kept, and the sample data has no such case). Time zones and daylight saving aren't handled (the logger's clock is taken as is).
- **No automated frontend tests.** The backend has 75 tests. The screens were checked by hand and with browser screenshots (Playwright).

### With one more hour

- **Undo an upload**: a list of recent uploads, each with an "Undo" button that removes the readings that file added and the fridge change it recorded. A file sent under the wrong logger number could then be fixed without going into the database.

## Working with AI tools

- The AI said logger files were "almost certainly CSV". I pushed back that they're likely Excel exports, so the app accepts both.
- **Which logger is in which fridge: I pushed back twice.** The AI stored the logger-to-fridge history, but only a seed file could fill it in. I asked "Does she have to modify the DB?", which led to the upload form (P2-8 in `plans/phase-2.md`, commit `36924df`). After that, the seed still held made-up history, so the demo never showed the form recording a move, and moves could only go forward in time, as if Summer always uploads in date order. I pointed out she can't: after a mid-week move, both files may come together. Now the history comes only from uploads, in any order (P2-9, commit `f821c22`, `test_files_can_be_uploaded_in_any_order` in `backend/tests/test_upload_form.py`).
