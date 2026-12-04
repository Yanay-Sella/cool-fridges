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
- **Submit the repo as actually worked in.** Messy history is fine, so commit as you go and don't squash or clean up.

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
- **Stack:** PLAN.md decisions D1–D7 all confirmed with their defaults (Vite + React + TS, api + nginx web services, stdlib sqlite3, Recharts). **Styling is Tailwind v4** (the user changed D5 from plain CSS): use utility classes, no new CSS files.
- **Backend:** one Python service (FastAPI was proposed) holding *all* data logic: parsing, rules, storage, API. No calculation microservice. Its architecture ideas go in a "how this would grow" section of NOTES instead.
- **Storage:** SQLite, in a Docker volume so data survives restarts.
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

- The repo is empty apart from this file and `.gitignore`. Nothing is committed yet.
- The build order lives in **`PLAN.md`**: vertical slices, a walking skeleton first, then the happy path, then the messy-data rules (Phase 2). Work one slice at a time and check its "Done when" list. Keep NOTES.md updated throughout.

## How to work here

- Keep it simple: a few well-explained decisions over many features. Every choice must be defendable in the follow-up interview.
- When a decision is made, add it to NOTES.md with a one-line reason.
- When the user rejects or corrects an AI suggestion, note it for NOTES.md's AI section. One candidate already: the AI first said the logger files were "almost certainly CSV", and the user pushed back that they're likely Excel, which led to accepting both.
- Commit in small steps with honest messages. The history is part of the submission.
