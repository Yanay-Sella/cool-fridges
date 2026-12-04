import csv
import io
import re
from datetime import datetime

LOGGER_ID_PATTERN = re.compile(r"TL-\d{4}", re.IGNORECASE)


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


def parse_logger_csv(content: bytes) -> list[tuple[str, float]]:
    """Read a clean `time,temperature` CSV (ISO times, °C) into (iso_timestamp, temp_c) pairs."""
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
            ts = datetime.fromisoformat(row["time"].strip())
        except (ValueError, AttributeError):
            raise UploadError(f"Line {line}: can't read the time '{row['time']}'.")
        try:
            temp = float(row["temperature"].strip())
        except (ValueError, AttributeError):
            raise UploadError(f"Line {line}: can't read the temperature '{row['temperature']}'.")
        readings.append((ts.isoformat(timespec="seconds"), temp))

    if not readings:
        raise UploadError("The file has no readings.")
    return readings
