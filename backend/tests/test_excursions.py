from datetime import datetime, timedelta

from app.excursions import find_brief_spikes, find_excursions, find_gaps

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
        {"start": at(15), "end": at(60), "duration_minutes": 45, "max_duration_minutes": 45, "max_temp": 7.1, "ended": True},
    ]


def test_tel_aviv_door_opening_is_a_brief_spike_not_an_excursion():
    # Tel Aviv Walk-in: 4.1 → 9.4 → 4.3. One reading above, back by the next one.
    assert find_excursions(readings(4.1, 9.4, 4.3)) == []
    assert find_brief_spikes(readings(4.1, 9.4, 4.3)) == [
        {"start": at(15), "end": at(30), "duration_minutes": 15, "max_duration_minutes": 15, "max_temp": 9.4, "ended": True},
    ]


def test_two_readings_in_a_row_above_are_an_excursion():
    assert find_excursions(readings(4.1, 5.6, 5.8, 4.3)) == [
        {"start": at(15), "end": at(45), "duration_minutes": 30, "max_duration_minutes": 30, "max_temp": 5.8, "ended": True},
    ]
    assert find_brief_spikes(readings(4.1, 5.6, 5.8, 4.3)) == []


def test_single_reading_above_next_to_missing_data_is_an_excursion():
    # We can't tell that it recovered (or when it started), so for safety it counts.
    followed_by_gap = timed((0, 4.1), (15, 9.4), (60, 4.3))
    assert find_excursions(followed_by_gap) == [
        {"start": at(15), "end": at(15), "duration_minutes": 0, "max_duration_minutes": 45, "max_temp": 9.4, "ended": True},
    ]
    assert find_brief_spikes(followed_by_gap) == []
    assert len(find_excursions(readings(4.1, 9.4, None, 4.3))) == 1  # followed by an ERR
    assert len(find_excursions(readings(4.1, None, 9.4, 4.3))) == 1  # after an ERR


def test_single_reading_above_at_the_edge_of_the_data_is_an_excursion():
    # Nothing before it shows it rising, or nothing after it shows it recovering.
    assert len(find_excursions(readings(9.4, 4.3))) == 1
    assert len(find_excursions(readings(4.1, 9.4))) == 1
    assert find_brief_spikes(readings(9.4, 4.3)) + find_brief_spikes(readings(4.1, 9.4)) == []


def test_excursion_at_the_start_of_the_data():
    assert find_excursions(readings(6.0, 5.5, 4.0, 4.1)) == [
        {"start": at(0), "end": at(30), "duration_minutes": 30, "max_duration_minutes": 30, "max_temp": 6.0, "ended": True},
    ]


def test_excursion_still_going_at_the_end_of_the_data():
    # No reading back in range: the excursion lasts at least until the last reading.
    assert find_excursions(readings(4.0, 5.5, 6.1, 6.4)) == [
        {"start": at(15), "end": at(45), "duration_minutes": 30, "max_duration_minutes": None, "max_temp": 6.4, "ended": False},
    ]


def test_two_separate_excursions():
    assert find_excursions(readings(5.2, 4.9, 4.0, 5.1, 5.6, 4.7)) == [
        {"start": at(0), "end": at(15), "duration_minutes": 15, "max_duration_minutes": 15, "max_temp": 5.2, "ended": True},
        {"start": at(45), "end": at(75), "duration_minutes": 30, "max_duration_minutes": 30, "max_temp": 5.6, "ended": True},
    ]


def test_error_readings_are_not_temperatures():
    # None is an ERR reading: it is missing data (a gap), so it splits the run above the limit in two,
    # and both edges next to it are uncertain.
    assert find_excursions(readings(4.0, None, 5.5, None, 6.0, 4.0)) == [
        {"start": at(30), "end": at(30), "duration_minutes": 0, "max_duration_minutes": 60, "max_temp": 5.5, "ended": True},
        {"start": at(60), "end": at(75), "duration_minutes": 15, "max_duration_minutes": 45, "max_temp": 6.0, "ended": True},
    ]
    assert find_excursions(readings(None, None)) == []


def timed(*pairs):
    """Readings at (minutes after START, temperature) pairs."""
    return [{"ts": at(minutes), "temp_c": t} for minutes, t in pairs]


def test_jerusalem_gap_is_found():
    # Jerusalem: 06:15 then nothing until 08:30.
    jerusalem = [
        {"ts": datetime(2026, 9, 14, 6, 0), "temp_c": 3.8},
        {"ts": datetime(2026, 9, 14, 6, 15), "temp_c": 3.9},
        {"ts": datetime(2026, 9, 14, 8, 30), "temp_c": 4.0},
        {"ts": datetime(2026, 9, 14, 8, 45), "temp_c": 3.9},
    ]
    assert find_gaps(jerusalem) == [
        {"start": datetime(2026, 9, 14, 6, 15), "end": datetime(2026, 9, 14, 8, 30), "minutes": 135},
    ]
    assert find_excursions(jerusalem) == []


def test_readings_30_minutes_apart_are_a_gap():
    # 30 minutes is one missed reading: already a gap. 15 minutes is the normal interval.
    assert find_gaps(timed((0, 4.0), (15, 4.0), (30, 4.0))) == []
    assert find_gaps(timed((0, 4.0), (30, 4.0))) == [{"start": at(0), "end": at(30), "minutes": 30}]


def test_error_readings_count_as_missing_data():
    # Even one ERR is a gap: it leaves 30 minutes between good readings.
    assert find_gaps(readings(4.0, None, 4.0)) == [{"start": at(0), "end": at(30), "minutes": 30}]
    assert find_gaps(readings(4.0, None, None, 4.0)) == [{"start": at(0), "end": at(45), "minutes": 45}]


def test_excursion_running_into_a_gap_is_at_least_x_up_to_y():
    # Last seen above at 10:30, next reading 12:30 is back in range: it ended somewhere in the gap.
    assert find_excursions(timed((0, 4.0), (15, 5.5), (30, 6.0), (150, 4.2))) == [
        {"start": at(15), "end": at(30), "duration_minutes": 15, "max_duration_minutes": 135, "max_temp": 6.0, "ended": True},
    ]


def test_excursion_coming_out_of_a_gap_could_have_started_in_it():
    assert find_excursions(timed((0, 4.0), (120, 6.0), (135, 4.0))) == [
        {"start": at(120), "end": at(135), "duration_minutes": 15, "max_duration_minutes": 135, "max_temp": 6.0, "ended": True},
    ]


def test_a_gap_splits_a_run_above_the_limit():
    # We only join what we saw: above before and after a gap is two excursions, each "up to" across the gap.
    assert find_excursions(timed((0, 6.0), (15, 6.5), (120, 6.2), (135, 4.0))) == [
        {"start": at(0), "end": at(15), "duration_minutes": 15, "max_duration_minutes": 120, "max_temp": 6.5, "ended": True},
        {"start": at(120), "end": at(135), "duration_minutes": 15, "max_duration_minutes": 120, "max_temp": 6.2, "ended": True},
    ]
