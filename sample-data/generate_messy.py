"""Generate the messy sample logger files in sample-data/messy/ (deterministic: same output every run).

Each file plants one or more of the traps from Summer's email, so reviewers can upload it and see
the trap handled. Same week as the clean files (Mon 14 – Sun 20 Sep 2026), 15-minute readings.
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


def main() -> None:
    OUT_DIR.mkdir(exist_ok=True)
    write_haifa()


if __name__ == "__main__":
    main()
