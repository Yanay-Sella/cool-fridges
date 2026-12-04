-- Database schema for cool-fridges. Applied on every startup, so every
-- statement must be safe to re-run (CREATE TABLE IF NOT EXISTS).
-- Tables are added slice by slice; see PLAN.md.

CREATE TABLE IF NOT EXISTS branches (
    id   INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS fridges (
    id        INTEGER PRIMARY KEY,
    branch_id INTEGER NOT NULL REFERENCES branches(id),
    name      TEXT NOT NULL,
    UNIQUE (branch_id, name)
);

-- A logger is the physical device (ID printed on it). It is not a fridge: it can move.
-- unit / date_order describe how its files are written (used from Phase 2 on).
CREATE TABLE IF NOT EXISTS loggers (
    id         TEXT PRIMARY KEY,
    unit       TEXT NOT NULL DEFAULT 'C'   CHECK (unit IN ('C', 'F')),
    date_order TEXT NOT NULL DEFAULT 'YMD' CHECK (date_order IN ('YMD', 'DMY'))
);

-- Which logger sat in which fridge, and when. Half-open range:
-- start_date <= day < end_date; end_date NULL means "still there".
CREATE TABLE IF NOT EXISTS logger_assignments (
    id         INTEGER PRIMARY KEY,
    logger_id  TEXT    NOT NULL REFERENCES loggers(id),
    fridge_id  INTEGER NOT NULL REFERENCES fridges(id),
    start_date TEXT    NOT NULL,
    end_date   TEXT,
    CHECK (end_date IS NULL OR end_date > start_date)
);

-- One row per uploaded logger file.
CREATE TABLE IF NOT EXISTS uploads (
    id          INTEGER PRIMARY KEY,
    filename    TEXT    NOT NULL,
    logger_id   TEXT    NOT NULL REFERENCES loggers(id),
    uploaded_at TEXT    NOT NULL,
    rows_read   INTEGER NOT NULL,
    rows_added  INTEGER
);

-- Readings belong to a logger, not a fridge (fridges get them through logger_assignments).
-- ts is local logger time as ISO 'YYYY-MM-DDTHH:MM:SS'. UNIQUE stops a re-upload counting twice.
CREATE TABLE IF NOT EXISTS readings (
    logger_id TEXT    NOT NULL REFERENCES loggers(id),
    ts        TEXT    NOT NULL,
    temp_c    REAL    NOT NULL,
    upload_id INTEGER NOT NULL REFERENCES uploads(id),
    UNIQUE (logger_id, ts)
);
