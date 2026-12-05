# The Ministry of Health limit for chilled food: above this a fridge is out of range.
LIMIT_C = 5.0


def find_excursions(readings: list[dict]) -> list[dict]:
    """Runs of readings above LIMIT_C in time-sorted readings; a run ends at the first reading back at or below it."""
    excursions = []
    current = None
    for reading in readings:
        if reading["temp_c"] is None:
            continue  # an error reading (ERR) says nothing about the temperature
        if reading["temp_c"] > LIMIT_C:
            if current is None:
                current = {"start": reading["ts"], "end": reading["ts"], "max_temp": reading["temp_c"], "ended": False}
            current["end"] = reading["ts"]
            current["max_temp"] = max(current["max_temp"], reading["temp_c"])
        elif current is not None:
            current["end"] = reading["ts"]
            current["ended"] = True
            excursions.append(current)
            current = None
    if current is not None:
        # The data stops while still above the limit: `end` is the last reading, so the duration is a minimum.
        excursions.append(current)

    for excursion in excursions:
        excursion["duration_minutes"] = int((excursion["end"] - excursion["start"]).total_seconds() // 60)
    return excursions
