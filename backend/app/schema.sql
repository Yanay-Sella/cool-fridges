-- Database schema for cool-fridges (PostgreSQL). Applied on every startup, so every
-- statement must be safe to re-run (CREATE TABLE IF NOT EXISTS).
-- Tables are added slice by slice; see plans/.

CREATE TABLE IF NOT EXISTS branches (
    id   integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name text NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS fridges (
    id        integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    branch_id integer NOT NULL REFERENCES branches(id),
    name      text    NOT NULL,
    UNIQUE (branch_id, name)
);

-- A logger is the physical device (ID printed on it). It is not a fridge: it can move.
-- unit / date_order describe how its files are written (used from Phase 2 on).
CREATE TABLE IF NOT EXISTS loggers (
    id         text PRIMARY KEY,
    unit       text NOT NULL DEFAULT 'C'   CHECK (unit IN ('C', 'F')),
    date_order text NOT NULL DEFAULT 'YMD' CHECK (date_order IN ('YMD', 'DMY'))
);

-- Which logger sat in which fridge, and when. Half-open range:
-- start_date <= day < end_date; end_date NULL means "still there". Filled only by uploads.
CREATE TABLE IF NOT EXISTS logger_assignments (
    id         integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    logger_id  text    NOT NULL REFERENCES loggers(id),
    fridge_id  integer NOT NULL REFERENCES fridges(id),
    start_date date    NOT NULL,
    end_date   date,
    CHECK (end_date IS NULL OR end_date > start_date)
);

-- One row per uploaded logger file.
CREATE TABLE IF NOT EXISTS uploads (
    id          integer     GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    filename    text        NOT NULL,
    logger_id   text        NOT NULL REFERENCES loggers(id),
    uploaded_at timestamptz NOT NULL DEFAULT now(),
    rows_read   integer     NOT NULL,
    rows_added  integer
);

-- Readings belong to a logger, not a fridge (fridges get them through logger_assignments).
-- ts is the logger's local wall-clock time, so no time zone. The primary key stops a
-- re-upload counting the same reading twice, and makes per-logger time-range queries fast.
-- temp_c NULL is an error reading: the logger wrote ERR at that time instead of a temperature.
CREATE TABLE IF NOT EXISTS readings (
    logger_id text             NOT NULL REFERENCES loggers(id),
    ts        timestamp        NOT NULL,
    temp_c    double precision,
    upload_id integer          NOT NULL REFERENCES uploads(id),
    PRIMARY KEY (logger_id, ts)
);
