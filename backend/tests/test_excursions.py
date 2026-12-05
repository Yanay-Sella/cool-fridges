from datetime import datetime, timedelta

from app.excursions import find_excursions

START = datetime(2026, 9, 16, 10, 0)


def readings(*temps):
    """Readings every 15 minutes from START with the given temperatures."""
    return [{"ts": START + i * timedelta(minutes=15), "temp_c": t} for i, t in enumerate(temps)]


def at(minutes):
    return START + timedelta(minutes=minutes)


def test_no_excursion():
    # Exactly 5.0 is within the limit: only "above 5°C" counts.
    assert find_excursions(readings(3.8, 4.2, 5.0, 4.9)) == []


def test_no_readings():
    assert find_excursions([]) == []


def test_one_excursion_ends_at_the_first_reading_back_in_range():
    assert find_excursions(readings(4.6, 5.4, 6.3, 7.1, 4.8, 4.5)) == [
        {"start": at(15), "end": at(60), "duration_minutes": 45, "max_temp": 7.1, "ended": True},
    ]


def test_single_reading_above_counts_until_the_next_reading():
    assert find_excursions(readings(4.1, 9.4, 4.3)) == [
        {"start": at(15), "end": at(30), "duration_minutes": 15, "max_temp": 9.4, "ended": True},
    ]


def test_excursion_at_the_start_of_the_data():
    assert find_excursions(readings(6.0, 5.5, 4.0, 4.1)) == [
        {"start": at(0), "end": at(30), "duration_minutes": 30, "max_temp": 6.0, "ended": True},
    ]


def test_excursion_still_going_at_the_end_of_the_data():
    # No reading back in range: the excursion lasts at least until the last reading.
    assert find_excursions(readings(4.0, 5.5, 6.1, 6.4)) == [
        {"start": at(15), "end": at(45), "duration_minutes": 30, "max_temp": 6.4, "ended": False},
    ]


def test_two_separate_excursions():
    assert find_excursions(readings(5.2, 4.9, 4.0, 5.1, 5.6, 4.7)) == [
        {"start": at(0), "end": at(15), "duration_minutes": 15, "max_temp": 5.2, "ended": True},
        {"start": at(45), "end": at(75), "duration_minutes": 30, "max_temp": 5.6, "ended": True},
    ]


def test_error_readings_are_not_temperatures():
    # None is an ERR reading: it neither starts nor ends an excursion.
    assert find_excursions(readings(4.0, None, 5.5, None, 6.0, 4.0)) == [
        {"start": at(30), "end": at(75), "duration_minutes": 45, "max_temp": 6.0, "ended": True},
    ]
    assert find_excursions(readings(None, None)) == []
