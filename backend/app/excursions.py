# The Ministry of Health limit for chilled food: above this a fridge is out of range.
LIMIT_C = 5.0

# This long or longer between two good readings is a gap: no data, never filled in. With 15-minute readings,
# one missed reading (or one ERR) is already a gap: the user's call, as any missing reading must be noted.
GAP_LIMIT_MINUTES = 30

# Fewer readings in a row than this above the limit is a brief spike (a door opening), not an excursion,
# as long as the readings on both sides are at or below the limit.
MIN_EXCURSION_READINGS = 2


def minutes_between(start, end) -> int:
    return int((end - start).total_seconds() // 60)


def find_gaps(readings: list[dict]) -> list[dict]:
    """Stretches of GAP_LIMIT_MINUTES or more between two good readings; ERR readings count as missing data."""
    good = [r for r in readings if r["temp_c"] is not None]
    gaps = []
    for before, after in zip(good, good[1:]):
        minutes = minutes_between(before["ts"], after["ts"])
        if minutes >= GAP_LIMIT_MINUTES:
            gaps.append({"start": before["ts"], "end": after["ts"], "minutes": minutes})
    return gaps


def scan_runs_above(readings: list[dict]) -> list[tuple[bool, dict]]:
    """Every run of readings above LIMIT_C in time-sorted readings, each with whether it is a brief spike.

    A run ends at the first reading back at or below the limit, and a gap splits it: we only join what was seen.
    Where data is missing next to a run (a gap or an ERR), duration_minutes is what was seen and
    max_duration_minutes the most it could have been (None: no end seen).
    """
    runs = []
    current = None
    previous = None  # the last good reading
    err_since_previous = False
    for reading in readings:
        if reading["temp_c"] is None:
            err_since_previous = True  # an ERR says nothing about the temperature: it is missing data
            continue
        gap = previous is not None and minutes_between(previous["ts"], reading["ts"]) >= GAP_LIMIT_MINUTES
        missing = gap or err_since_previous
        above = reading["temp_c"] > LIMIT_C

        if current is not None and (gap or not above):
            # The run is over. If data is missing just before this reading, the fridge was last seen
            # above at `previous`, and could have stayed above until this reading.
            current["end"] = previous["ts"] if missing else reading["ts"]
            current["max_end"] = reading["ts"]
            current["ended"] = True
            current["seen_fall"] = not missing
            runs.append(current)
            current = None

        if above:
            if current is None:
                # With data missing before it, the run could have started as early as the last good reading.
                max_start = previous["ts"] if missing and previous is not None else reading["ts"]
                current = {
                    "start": reading["ts"], "max_start": max_start, "max_temp": reading["temp_c"], "ended": False,
                    "readings": 0, "seen_rise": previous is not None and not missing,
                }
            current["max_temp"] = max(current["max_temp"], reading["temp_c"])
            current["readings"] += 1

        previous = reading
        err_since_previous = False

    if current is not None:
        # The data stops while still above the limit: `end` is the last reading, so the duration is a minimum.
        current["end"] = previous["ts"]
        current["max_end"] = None
        current["seen_fall"] = False
        runs.append(current)

    result = []
    for x in runs:
        # A brief spike (e.g. a door opening): too short to count, and seen to rise from and fall back to
        # the limit with no data missing on either side. Otherwise we can't tell that it recovered: an excursion.
        brief = x["readings"] < MIN_EXCURSION_READINGS and x["seen_rise"] and x["seen_fall"]
        result.append((brief, {
            "start": x["start"],
            "end": x["end"],
            "duration_minutes": minutes_between(x["start"], x["end"]),
            # Equal to duration_minutes when no data is missing around it; None when no end was seen.
            "max_duration_minutes": minutes_between(x["max_start"], x["max_end"]) if x["max_end"] else None,
            "max_temp": x["max_temp"],
            "ended": x["ended"],
        }))
    return result


def find_excursions(readings: list[dict]) -> list[dict]:
    """The times above LIMIT_C that count: MIN_EXCURSION_READINGS or more in a row, or any next to missing data."""
    return [run for brief, run in scan_runs_above(readings) if not brief]


def find_brief_spikes(readings: list[dict]) -> list[dict]:
    """Runs above LIMIT_C too short to count (e.g. a door opening): shown, but not a problem."""
    return [run for brief, run in scan_runs_above(readings) if brief]
