"""Generate the messy sample logger files in sample-data/messy/ (deterministic: same output every run).

Each file plants one or more of the traps from Summer's email, so reviewers can upload it and see
the trap handled. Same week as the clean files (Mon 14 – Sun 20 Sep 2026), 15-minute readings.
Some loggers also have a clean file for that week, and the first stored reading wins, so this folder is a
separate set: upload it into an empty database (`docker compose down -v`) instead of clean/.
Run: python3 sample-data/generate_messy.py
"""

import csv
import math
import random
from datetime import datetime, timedelta
from pathlib import Path

OUT_DIR = Path(__file__).parent / "messy"
WEEK_START = datetime(2026, 9, 14)
STEP = timedelta(minutes=15)
READINGS_PER_WEEK = 7 * 24 * 4
ERR_AT = datetime(2026, 9, 14, 6, 30)  # Haifa's failed reading, Mon 14 Sep 06:30
# Jerusalem's gap, as in the email: a reading at 06:15, then nothing until 08:30.
GAP_AFTER = datetime(2026, 9, 14, 6, 15)
GAP_UNTIL = datetime(2026, 9, 14, 8, 30)
# Tel Aviv's door opening, as in the email: 4.1 → 9.4 → 4.3 (Mon 14 Sep, TL-0417 still in the Walk-in).
DOOR_SPIKE = {
    datetime(2026, 9, 14, 8, 0): 4.1,
    datetime(2026, 9, 14, 8, 15): 9.4,
    datetime(2026, 9, 14, 8, 30): 4.3,
}
# Tel Aviv's out-of-order row: 05:45 is listed after 06:30.
LATE_ROW = datetime(2026, 9, 14, 5, 45)
PLACE_AFTER = datetime(2026, 9, 14, 6, 30)


def write_haifa() -> None:
    """Haifa's old TL-0231: °F values (a healthy ~3.6 °C reads ~38.5 °F), day/month dates and one ERR."""
    rng = random.Random(231)
    path = OUT_DIR / f"TL-0231_{WEEK_START:%Y-%m-%d}.csv"
    with path.open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["time", "temperature"])
        for i in range(READINGS_PER_WEEK):
            ts = WEEK_START + i * STEP
            temp_c = 3.6 + 0.3 * math.sin(i / 8 * 2 * math.pi) + rng.uniform(-0.15, 0.15)
            temperature = "ERR" if ts == ERR_AT else f"{temp_c * 9 / 5 + 32:.1f}"
            writer.writerow([f"{ts:%d/%m/%Y %H:%M}", temperature])
    print(f"wrote {path}")


def write_jerusalem() -> None:
    """Jerusalem's TL-0512: a normal week (like the clean file) with no readings from 06:15 to 08:30 on Mon 14 Sep."""
    rng = random.Random(512)
    path = OUT_DIR / f"TL-0512_{WEEK_START:%Y-%m-%d}.csv"
    with path.open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["time", "temperature"])
        for i in range(READINGS_PER_WEEK):
            ts = WEEK_START + i * STEP
            temp_c = 3.6 + 0.3 * math.sin(i / 8 * 2 * math.pi) + rng.uniform(-0.15, 0.15)
            if GAP_AFTER < ts < GAP_UNTIL:
                continue  # the logger recorded nothing here
            writer.writerow([f"{ts:%Y-%m-%d %H:%M}", f"{temp_c:.1f}"])
    print(f"wrote {path}")


def write_tel_aviv() -> None:
    """Tel Aviv's TL-0417: swapped columns, the 05:45 row listed after 06:30, and a door-opening spike."""
    rng = random.Random(417)
    rows = []
    for i in range(READINGS_PER_WEEK):
        ts = WEEK_START + i * STEP
        temp_c = 3.9 + 0.3 * math.sin(i / 8 * 2 * math.pi) + rng.uniform(-0.15, 0.15)
        temp_c = DOOR_SPIKE.get(ts, temp_c)
        rows.append((ts, f"{temp_c:.1f}"))
    late = next(row for row in rows if row[0] == LATE_ROW)
    rows.remove(late)
    rows.insert(rows.index(next(row for row in rows if row[0] == PLACE_AFTER)) + 1, late)

    path = OUT_DIR / f"TL-0417_{WEEK_START:%Y-%m-%d}.csv"
    with path.open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["temperature", "time"])  # columns the other way round from the other branches
        for ts, temperature in rows:
            writer.writerow([temperature, f"{ts:%Y-%m-%d %H:%M}"])
    print(f"wrote {path}")


def main() -> None:
    OUT_DIR.mkdir(exist_ok=True)
    write_haifa()
    write_jerusalem()
    write_tel_aviv()


if __name__ == "__main__":
    main()
