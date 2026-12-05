# Phase 2 plan: the messy data

Planned with the user after Phase 1 ([phase-1.md](phase-1.md), which also holds the stack, the repo layout and the rules for every slice). Same rules as Phase 1: one slice at a time, a pytest test for every trap, the app still runs with `docker compose up --build`, and every "Done when" check is run.

**Messy sample files (every slice):** each slice adds its trap to `sample-data/messy/`, made by the generator script (`sample-data/generate_messy.py`), so reviewers can upload the files and see each trap handled. Every slice's "Done when" includes uploading its messy file through the UI. By the end the folder holds:
- Haifa: °F with day/month dates and an `ERR`
- Tel Aviv: the door spike, rows out of order and swapped columns
- Jerusalem: the 06:15 → 08:30 gap and a repeated row
- one `.xlsx` file

They share dates and some loggers with `sample-data/clean/`, so they are a separate set: upload them into an empty database instead of the clean files (the user's call, made in P2-3).

**Already handled by the Phase 1 design** (no slice needed)
- Out-of-order rows (Tel Aviv 05:45 after 06:30): every query is `ORDER BY ts`; covered by `test_readings_are_sorted_and_limited_to_the_range`.
- Identical duplicate rows (Jerusalem 06:15 twice): readings are unique per (logger, time), so the second copy is skipped. P2-6 adds a test for duplicates *inside one file*.
- Columns in a different order: the CSV is read by header name, so order doesn't matter.
- Logger moved between fridges (TL-0417): dated assignments. Hand-typed branch names ("tel aviv") never reach us: names come from the seed, not the files.

**Decided not to build** (the user's calls)
- Same time uploaded with *different* values: the sample table has no such case (Jerusalem's duplicate is identical). If it happens, the first stored value is kept; this is written down in NOTES, with no code.
- Early warning for a slow rise below 5°C: the inspector asks about *above* 5°C; warnings below it would be noise. (Weekly uploads couldn't prevent a loss anyway.)
- Time zones / DST: times stay the logger's own clock, as now.
- Merging excursions split by a short dip: **not merged**. Rishon shows two excursions (45 min, then 27 h 30 min) because it really was at or below 5°C for an hour in between, and the inspector's question is literal.
- Header names other than `time` / `temperature`: rejected on purpose (see P2-6).

## P2-1: Haifa's °F logger and day/month dates

- **Backend:** use the `unit` and `date_order` each logger already has. `DMY` loggers have dates read as `14/09/2026 06:00`; `YMD` loggers have ISO dates. `F` loggers are converted to °C on upload (`(f − 32) × 5/9`, so the stored value is always °C). Remove the "refused until Phase 2" check.
- **Sanity check, as a backup to the setting:** a °C logger with readings ≥ 30 or a °F logger with readings < 20 rejects the file with a clear message ("Logger TL-0512 is set to °C, but this file has readings up to 38.3. Are they °F?"). Nothing is stored, so wrong-unit data can never raise a fake alarm.
- **Tests:** a Haifa file is stored in °C (38.3 °F → 3.5 °C) with the right dates; a °F-looking file for a °C logger is rejected and names the logger.

**Done when:** Haifa's file uploads, its fridge page shows ~3–4 °C, and the overview no longer says "No readings yet" for Haifa.

## P2-2: `ERR` readings

- **DB:** `readings.temp_c` becomes nullable; NULL means "the logger recorded an error here". (A schema change: existing databases need `docker compose down -v`; note it in the README.)
- **Backend:** a temperature cell of `ERR` (any case) is stored as an error reading. Any *other* non-number still rejects the file, naming the line. The upload result reports how many error readings the file had. The excursion detector skips error readings.
- **Frontend:** error readings show on the chart as markers, and the fridge page lists them ("1 failed reading: Mon 14 Sep 06:30").
- **Tests:** `ERR` is stored, not dropped, and doesn't crash; it's counted in the upload result; it isn't treated as a temperature.

## P2-3: Gaps, and "at least X, up to Y"

- **Rule:** a gap is 30 minutes or more between two good readings, so one missed reading is a gap (changed from "more than 30" by the user after implementing it). Error readings count as missing data. The gap limit is one named constant.
- **Backend:** the readings endpoint also returns the gaps (`start`, `end`, `minutes`). An excursion next to a gap (or next to an error reading) is uncertain: its known length is "at least X", and the most it could be, including the gap, is "up to Y". Excursions get a `max_duration_minutes` next to `duration_minutes`.
- **Frontend:** the chart line breaks at a gap and the gap is shaded grey; the fridge page lists gaps. The excursion list, report and Excel show "at least X, up to Y" where it applies.
- **Tests:** a gap in normal data is found (Jerusalem 06:15 → 08:30); an excursion that runs into a gap gets both numbers; readings 30 minutes apart are a gap, 15 minutes apart are not.

## P2-4: A door opening is not an alarm

- **Rule:** at least **2 readings in a row** above 5°C (~30 min) is an excursion. A single reading above 5°C is a **brief spike**: listed on the fridge page and in the report, but it doesn't count for the overview status. The minimum is one named constant.
- **Exception, for safety:** a single reading above 5°C next to a gap or error reading counts as an excursion, because we can't tell that it recovered. The same goes for one at the very start or end of the data shown (decided while implementing it).
- **Tests:** Tel Aviv's `4.1 → 9.4 → 4.3` is a spike, not an excursion; two readings above make an excursion; a single reading above followed by a gap is an excursion.

## P2-5: `.xlsx` uploads

- **Backend:** `.xlsx` files are read with openpyxl (first sheet), with exactly the same rules as CSV: the same required headers, per-logger unit and date format, `ERR` handling, and line numbers in errors. Excel date cells and text dates are both accepted.
- **Frontend:** the file picker accepts `.xlsx`.
- **Tests:** the same readings as a CSV give the same stored result; a bad cell is reported with its row number.
- **Messy sample:** Rishon's week as `TL-0388_2026-09-14.xlsx` (the same readings as its clean CSV), which also makes the messy folder a complete set.

## P2-6: Strict column names, stated up front

- **Rule (the user's call):** the file must have the columns `time` and `temperature`. Any order and letter case is fine, and extra columns are ignored. Any other header names reject the file. No guessing: renaming a header takes seconds, while a wrong guess means wrong data.
- **Frontend:** the Upload page states the required names and formats before upload, including that `.xlsx` is accepted and Haifa's day/month dates are fine.
- **Backend:** the error lists the required names and the names found.
- **Tests:** swapped columns plus an extra column upload fine; "Temp" instead of "temperature" is rejected with both names in the message; a file that repeats a row stores it once.
- **Also (added while building):** a name used twice (two `temperature` columns) is refused too, not guessed. Whether to accept more names is a question for Summer in NOTES.
- **Messy sample:** Jerusalem's file lists 06:15 twice, as in the email (665 rows read, 664 stored).

## P2-7: Missing data (stale loggers, no logger, no readings)

- **Why:** the overview judges a fridge on its last 7 days *with data*, so a fridge whose logger stopped sending keeps showing a green "OK" on old data. Summer: *"I never know if the logger died."*
- **Rule:** a fridge is **stale** when its latest reading is more than **2 days** older than the newest reading in the app. Weekly files all end around the same day, so a missing file shows up as a fridge days behind the others. The limit is one named constant. It is measured against the newest data, not today's date, because data arrives in weekly batches.
- **Backend:** `/api/overview` gives each fridge a list of missing-data warnings: `stale` (with the date of its last reading), `no_logger` (no logger assigned today) and `no_readings` (never any data). The excursion status (`problem` / `ok`) stays separate, so a fridge can have both.
- **Frontend:** a new orange **Missing data** section on the overview, under Needs attention. Like Needs attention it is an extra: the fridges also stay under their branch. Cards show the warnings in orange ("⚠ No data since Wed 16 Sep", "No logger assigned", "No readings yet"), with an icon and words, not colour alone.
- **Tests:** a fridge 3 days behind the newest data is stale and 1 day behind isn't; a fridge with no logger, and one with no readings, get their warnings; a fridge can be `problem` and stale at once.

**Done when:** after uploading `sample-data/clean/`, Tel Aviv Walk-in (no logger, last data 16 Sep) is under Missing data in orange and also under Tel Aviv; pytest passes.

## Later, if time allows

- UI to manage logger ↔ fridge assignments (today they live in `seed.json`).
- Phone polish.
- `NOTES.md` completed to the brief, and the README checked on a fresh clone.
