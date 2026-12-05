import csv
import io
import re
from datetime import datetime
from zipfile import BadZipFile

from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException

LOGGER_ID_PATTERN = re.compile(r"TL-\d{4}", re.IGNORECASE)

# A fridge reading this high on a °C logger, or this low on a °F one, means the unit is set wrong.
MAX_PLAUSIBLE_C = 30.0
MIN_PLAUSIBLE_F = 20.0


class UploadError(Exception):
    """A problem with an uploaded file, worded for Summer (shown as-is in the UI)."""


def logger_id_from_filename(filename: str) -> str:
    """Find the logger ID (e.g. 'TL-0417') anywhere in the file name."""
    match = LOGGER_ID_PATTERN.search(filename)
    if match is None:
        raise UploadError(
            "Can't tell which logger this file is from. "
            "Rename it so the name includes the logger number, e.g. TL-0417_week38.csv."
        )
    return match.group().upper()


def read_csv_rows(content: bytes) -> list[tuple[str, list]]:
    """A CSV's non-blank rows as (where, cells), header first; `where` tells Summer where to look ("Line 3")."""
    try:
        text = content.decode("utf-8-sig")  # utf-8-sig also strips the BOM Excel adds
    except UnicodeDecodeError:
        raise UploadError("This doesn't look like a CSV text file. Upload a .csv or .xlsx file.")
    reader = csv.reader(io.StringIO(text))
    return [(f"Line {reader.line_num}", cells) for cells in reader if any(c.strip() for c in cells)]


def read_xlsx_rows(content: bytes) -> list[tuple[str, list]]:
    """The first sheet's non-empty rows as (where, cells), header first; date cells come back as datetimes."""
    try:
        workbook = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    except (BadZipFile, InvalidFileException):
        raise UploadError("Can't open this file as an Excel workbook (.xlsx).")
    try:
        rows = workbook.worksheets[0].iter_rows(values_only=True)
        return [
            (f"Row {number}", list(cells))
            for number, cells in enumerate(rows, start=1)
            if any(c is not None and str(c).strip() for c in cells)
        ]
    finally:
        workbook.close()  # read-only workbooks keep the file open until closed


def parse_logger_file(
    content: bytes, filename: str, logger_id: str, unit: str, date_order: str
) -> list[tuple[datetime, float | None]]:
    """Read a CSV or .xlsx logger file into (timestamp, temp_c) pairs; temp_c is None where the logger wrote ERR.

    Both formats follow the same rules: `time` and `temperature` columns, the logger's unit and date order.
    """
    rows = read_xlsx_rows(content) if filename.lower().endswith(".xlsx") else read_csv_rows(content)
    if not rows:
        raise UploadError("The file is empty.")

    # Strict names, no guessing: renaming a header takes seconds, a wrong guess stores the wrong column.
    headers = ["" if h is None else str(h).strip().lower() for h in rows[0][1]]
    if headers.count("time") != 1 or headers.count("temperature") != 1:
        found = ", ".join(str(h).strip() for h in rows[0][1] if h is not None and str(h).strip()) or "nothing"
        raise UploadError(
            "The first row must name one 'time' column and one 'temperature' column (any order, other columns "
            f"are ignored). This file's first row has: {found}. Rename the headers and upload it again."
        )
    time_column, temp_column = headers.index("time"), headers.index("temperature")

    readings = []
    for where, cells in rows[1:]:
        time_cell = cells[time_column] if time_column < len(cells) else None
        temp_cell = cells[temp_column] if temp_column < len(cells) else None

        if isinstance(time_cell, datetime):
            ts = time_cell  # an Excel date cell is already a date: no day/month question
        else:
            time_text = "" if time_cell is None else str(time_cell).strip()
            try:
                if date_order == "DMY":
                    ts = datetime.strptime(time_text, "%d/%m/%Y %H:%M")
                else:
                    ts = datetime.fromisoformat(time_text)
            except ValueError:
                example = "14/09/2026 06:00" if date_order == "DMY" else "2026-09-14 06:00"
                raise UploadError(
                    f"{where}: can't read the time '{time_text}'. Logger {logger_id} writes times like {example}."
                )

        # ERR is the logger saying it failed to measure: kept as an error reading, not dropped.
        # Anything else that isn't a number is a broken file, so it is refused.
        temp_text = "" if temp_cell is None else str(temp_cell).strip()
        if temp_text.upper() == "ERR":
            readings.append((ts, None))
            continue
        try:
            temp = float(temp_text)
        except ValueError:
            raise UploadError(f"{where}: can't read the temperature '{temp_text}'.")
        readings.append((ts, temp))

    if not readings:
        raise UploadError("The file has no readings.")

    # A backup to the logger's unit setting: refuse the file rather than raise a fake alarm.
    temps = [temp for _, temp in readings if temp is not None]
    if unit == "C" and temps and max(temps) >= MAX_PLAUSIBLE_C:
        raise UploadError(
            f"Logger {logger_id} is set to °C, but this file has readings up to {max(temps)}. Are they °F?"
        )
    if unit == "F" and temps and min(temps) < MIN_PLAUSIBLE_F:
        raise UploadError(
            f"Logger {logger_id} is set to °F, but this file has readings as low as {min(temps)}. Are they °C?"
        )
    if unit == "F":
        # Stored values are always °C, at 1 decimal like the °C loggers (0.1 °F ≈ 0.06 °C).
        readings = [(ts, None if temp is None else round((temp - 32) * 5 / 9, 1)) for ts, temp in readings]
    return readings
