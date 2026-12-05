import csv
import io
import re
from datetime import datetime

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


def parse_logger_csv(content: bytes, logger_id: str, unit: str, date_order: str) -> list[tuple[datetime, float | None]]:
    """Read a `time,temperature` CSV into (timestamp, temp_c) pairs; temp_c is None where the logger wrote ERR."""
    try:
        text = content.decode("utf-8-sig")  # utf-8-sig also strips the BOM Excel adds
    except UnicodeDecodeError:
        raise UploadError("This doesn't look like a CSV text file.")

    reader = csv.DictReader(io.StringIO(text))
    headers = [h.strip().lower() for h in reader.fieldnames or []]
    if "time" not in headers or "temperature" not in headers:
        raise UploadError(
            f"Expected columns 'time' and 'temperature', found: {', '.join(headers) or 'nothing'}."
        )
    reader.fieldnames = headers

    readings = []
    for row in reader:
        line = reader.line_num
        try:
            if date_order == "DMY":
                ts = datetime.strptime(row["time"].strip(), "%d/%m/%Y %H:%M")
            else:
                ts = datetime.fromisoformat(row["time"].strip())
        except (ValueError, AttributeError):
            example = "14/09/2026 06:00" if date_order == "DMY" else "2026-09-14 06:00"
            raise UploadError(
                f"Line {line}: can't read the time '{row['time']}'. Logger {logger_id} writes times like {example}."
            )
        # ERR is the logger saying it failed to measure: kept as an error reading, not dropped.
        # Anything else that isn't a number is a broken file, so it is refused.
        if (row["temperature"] or "").strip().upper() == "ERR":
            readings.append((ts, None))
            continue
        try:
            temp = float(row["temperature"].strip())
        except (ValueError, AttributeError):
            raise UploadError(f"Line {line}: can't read the temperature '{row['temperature']}'.")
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
