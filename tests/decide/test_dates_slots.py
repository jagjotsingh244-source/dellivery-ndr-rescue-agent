"""Dates and slots: today to 3 days ahead, no Sundays, and no slot that has already started."""
from datetime import date, datetime

import pytest

from app.decide.dates_slots import why_not
from app.foundation.india_clock import INDIA

TUESDAY_1050 = datetime(2026, 12, 22, 10, 50, tzinfo=INDIA)


@pytest.mark.parametrize("day, slot, answer", [
    (date(2026, 12, 22), "morning", "already_passed"),   # the TMS said OK to this one
    (date(2026, 12, 22), "afternoon", None),
    (date(2026, 12, 21), "evening", "already_passed"),
    (date(2026, 12, 23), "morning", None),
    (date(2026, 12, 25), "evening", None),               # the last allowed day
    (date(2026, 12, 26), "morning", "too_far"),
])
def test_what_is_allowed_on_a_tuesday_morning(day, slot, answer):
    assert why_not(day, slot, TUESDAY_1050) == answer


def test_never_on_a_sunday():
    thursday = datetime(2026, 12, 24, 9, 0, tzinfo=INDIA)
    assert why_not(date(2026, 12, 27), "morning", thursday) == "sunday"


@pytest.mark.parametrize("hour, minute, answer", [(11, 59, None), (12, 0, "already_passed")])
def test_a_slot_closes_the_moment_it_starts(hour, minute, answer):
    now = datetime(2026, 12, 22, hour, minute, tzinfo=INDIA)
    assert why_not(date(2026, 12, 22), "afternoon", now) == answer
