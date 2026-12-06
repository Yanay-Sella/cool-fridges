"""Generate the clean sample logger files in sample-data/clean/ (deterministic: same output every run).

One week (Mon 14 – Sun 20 Sep 2026) of 15-minute readings per °C logger, as `time,temperature`,
plus TL-0417's week before (7 – 13 Sep, in the Walk-in), so its move on 17 Sep is recorded as in real use.
No traps here: those come in the Phase 2 "messy" files. The one real problem planted is
Rishon's slow warm-up, which the app must catch. Run: python3 sample-data/generate_clean.py
"""

import csv
import math
import random
from datetime import datetime, timedelta
from pathlib import Path

OUT_DIR = Path(__file__).parent / "clean"
WEEK_START = datetime(2026, 9, 14)
STEP = timedelta(minutes=15)
READINGS_PER_WEEK = 7 * 24 * 4

# Haifa's TL-0231 is in generate_messy.py: it records °F with day/month dates.
LOGGERS = {
    "TL-0512": {"base": 3.6, "seed": 512},  # Jerusalem, Dairy
    "TL-0417": {"base": 3.9, "seed": 417},  # Tel Aviv: Walk-in until 17 Sep, then Display 2
    "TL-0388": {"base": 3.4, "seed": 388},  # Rishon LeZion, Cream cakes (slow warm-up below)
}
WEEK_BEFORE_SEED = 4170  # TL-0417's 7 – 13 Sep file, all in the Walk-in

# Rishon's cream-cake fridge slowly dies: from Wed 16 Sep 00:00 it warms ~0.15 °C an hour
# for 36 hours (crossing 5 °C mid-morning Wed), stays warm until a repair on Thu 17 Sep 14:00,
# then cools back down over two hours.
WARMUP_START = datetime(2026, 9, 16, 0, 0)
WARMUP_PEAK = datetime(2026, 9, 17, 12, 0)
REPAIR = datetime(2026, 9, 17, 14, 0)
COOLED = datetime(2026, 9, 17, 16, 0)
PEAK_RISE = 5.4  # °C above the normal level at the peak


def warmup_offset(ts: datetime) -> float:
    """Extra °C on top of normal for Rishon's failing fridge at time ts."""
    if ts < WARMUP_START or ts >= COOLED:
        return 0.0
    if ts < WARMUP_PEAK:
        return PEAK_RISE * (ts - WARMUP_START) / (WARMUP_PEAK - WARMUP_START)
    if ts < REPAIR:
        return PEAK_RISE
    return PEAK_RISE * (COOLED - ts) / (COOLED - REPAIR)


def write_week(logger_id: str, base: float, week_start: datetime, seed: int) -> None:
    """Write one week of a logger's readings to clean/{logger_id}_{week_start}.csv."""
    rng = random.Random(seed)
    path = OUT_DIR / f"{logger_id}_{week_start:%Y-%m-%d}.csv"
    with path.open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["time", "temperature"])
        for i in range(READINGS_PER_WEEK):
            ts = week_start + i * STEP
            # Normal fridge: small compressor cycle (~2 h) plus sensor noise.
            temp = base + 0.3 * math.sin(i / 8 * 2 * math.pi) + rng.uniform(-0.15, 0.15)
            if logger_id == "TL-0388":
                temp += warmup_offset(ts)
            writer.writerow([f"{ts:%Y-%m-%d %H:%M}", f"{temp:.1f}"])
    print(f"wrote {path}")


def main() -> None:
    OUT_DIR.mkdir(exist_ok=True)
    for logger_id, cfg in LOGGERS.items():
        write_week(logger_id, cfg["base"], WEEK_START, cfg["seed"])
    write_week("TL-0417", LOGGERS["TL-0417"]["base"], WEEK_START - timedelta(days=7), WEEK_BEFORE_SEED)

if __name__ == "__main__":
    main()
