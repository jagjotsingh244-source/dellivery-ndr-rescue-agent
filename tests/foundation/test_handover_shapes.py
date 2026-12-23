"""Handover shapes: a wrong, missing or extra field is stopped at once."""
from datetime import date

import pytest
from pydantic import ValidationError

from app.foundation.handover_shapes import Booking, Case, Event, Facts

CASE = dict(id="c1", awb="DLV1", brand="Plum", reason="CUSTOMER_NOT_REACHABLE", language="hinglish")
BOOKING = dict(awb="DLV1", day=date(2026, 12, 24), slot="evening")


def test_good_information_passes():
    assert Case(**CASE).language == "hinglish"
    assert Booking(**BOOKING).slot == "evening"
    assert Facts(wants=("yes",)).wants == ("yes",)
    assert Event(awb="DLV1", box="decide", what="slot allowed", why="within 3 days").box == "decide"


@pytest.mark.parametrize("change", [
    {"slot": "eve"},            # one box changed a name and the other didn't know
    {"day": "2026-12-24"},      # text where a real date belongs
    {"day": None},
    {"awb": ""},
    {"time": "6 PM"},           # a field nobody agreed on
])
def test_a_wrong_booking_is_stopped(change):
    with pytest.raises(ValidationError):
        Booking(**{**BOOKING, **change})


@pytest.mark.parametrize("field", list(CASE))
def test_a_case_with_a_missing_field_is_stopped(field):
    with pytest.raises(ValidationError, match=field):
        Case(**{k: v for k, v in CASE.items() if k != field})


def test_nothing_changes_on_the_way():
    with pytest.raises(ValidationError):
        Booking(**BOOKING).slot = "morning"
