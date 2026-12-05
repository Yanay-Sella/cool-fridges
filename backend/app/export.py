import io
from datetime import date, datetime, timezone

from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from app.excursions import GAP_LIMIT_MINUTES, LIMIT_C

TIME_FORMAT = "yyyy-mm-dd hh:mm"
BOLD = Font(bold=True)
ERR = "ERR"  # written where the logger recorded an error instead of a temperature, as in its own file


def add_table(sheet: Worksheet, headers: list[str], rows: list[list], widths: list[int], time_columns: list[int]) -> None:
    """Append a bold, filterable header row and the data rows; time_columns (1-based) get a date-time format."""
    sheet.append(headers)
    header_row = sheet.max_row
    for cell in sheet[header_row]:
        cell.font = BOLD
    for row in rows:
        sheet.append(row)
        for column in time_columns:
            sheet.cell(row=sheet.max_row, column=column).number_format = TIME_FORMAT
    for column, width in enumerate(widths, start=1):
        sheet.column_dimensions[get_column_letter(column)].width = width
    sheet.freeze_panes = sheet.cell(row=header_row + 1, column=1)
    sheet.auto_filter.ref = f"A{header_row}:{get_column_letter(len(headers))}{sheet.max_row}"


def build_workbook(title: str, branch: str, from_: date, to: date, fridges: list[dict]) -> bytes:
    """An .xlsx with Summary, Times above the limit and Readings sheets, for a whole branch or one fridge.

    `title` names what is exported; `fridges` holds one {"name", "readings", "excursions", "brief_spikes"} per fridge for from_..to.
    """
    workbook = Workbook()

    summary = workbook.active
    summary.title = "Summary"
    summary.append([f"Squanchy Bakery · {title} · {from_:%d %b %Y} – {to:%d %b %Y}"])
    summary["A1"].font = Font(bold=True, size=14)
    summary.append([f"Limit: above {LIMIT_C:g} °C. A time above it runs from the first reading above to the first reading back at or below. A single reading above with readings at or below on both sides is a brief spike (e.g. a door opening) and isn't counted."])
    summary.append([f"{GAP_LIMIT_MINUTES} minutes or more between good readings is a gap (no data, e.g. a missed or ERR reading). Next to a gap, a time above the limit is 'at least' its minutes, up to its 'Up to minutes'."])
    # The server clock may be UTC (it is in Docker), so say so rather than pass it off as local time.
    summary.append([f"Generated {datetime.now(timezone.utc):%d %b %Y %H:%M} UTC by Cool Fridges. Reading times are the logger's local time."])
    summary.append([])
    summary_rows = []
    for fridge in fridges:
        readings, excursions = fridge["readings"], fridge["excursions"]
        last = readings[-1] if readings else None
        summary_rows.append([
            fridge["name"],
            ", ".join(sorted({r["logger_id"] for r in readings})),
            len(readings),
            sum(1 for r in readings if r["temp_c"] is None),
            len(excursions),
            sum(x["duration_minutes"] for x in excursions),
            max((x["max_temp"] for x in excursions), default=None),
            len(fridge["brief_spikes"]),
            last["ts"] if last else None,
            (ERR if last["temp_c"] is None else last["temp_c"]) if last else None,
        ])
    add_table(
        summary,
        ["Fridge", "Logger", "Readings", "Failed readings (ERR)", f"Times above {LIMIT_C:g} °C", f"Minutes above {LIMIT_C:g} °C",
         "Highest °C when above", "Brief spikes (not counted)", "Last reading", "Last °C"],
        summary_rows,
        [18, 12, 10, 12, 16, 14, 16, 14, 18, 10],
        time_columns=[9],
    )

    times = workbook.create_sheet(f"Times above {LIMIT_C:g} °C")
    add_table(
        times,
        # "Minutes" is what the readings show; with data missing next to it, it could have lasted up to "Up to minutes".
        ["Fridge", "Start", "End", "Minutes", "Up to minutes (data missing)", "Highest °C", "Still above at end of period"],
        [
            [
                fridge["name"], x["start"], x["end"], x["duration_minutes"],
                x["max_duration_minutes"] if x["max_duration_minutes"] != x["duration_minutes"] else None,
                x["max_temp"], "" if x["ended"] else "yes",
            ]
            for fridge in fridges
            for x in fridge["excursions"]
        ],
        [18, 18, 18, 10, 16, 12, 26],
        time_columns=[2, 3],
    )

    # Same columns as Summer's own weekly sheet, but sorted, without duplicates and on the right fridge.
    readings_sheet = workbook.create_sheet("Readings")
    add_table(
        readings_sheet,
        ["Logger", "Branch", "Fridge", "Time", "Temp °C"],
        [
            [r["logger_id"], branch, fridge["name"], r["ts"], ERR if r["temp_c"] is None else r["temp_c"]]
            for fridge in fridges
            for r in fridge["readings"]
        ],
        [10, 16, 18, 18, 10],
        time_columns=[4],
    )

    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()
