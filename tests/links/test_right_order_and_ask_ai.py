"""Right order + Ask the AI: "come tomorrow evening, then stop messaging me" books first, then opts out."""
from datetime import timedelta

import pytest

from app.conversation import stages
from app.conversation.suggest_answer import suggest
from app.decide.dates_slots import SUNDAY
from app.foundation import india_clock
from app.foundation.handover_shapes import Facts
from app.intake.open_case import open_case
from app.timeline.one_file import open_file

TODAY = india_clock.now().date()
DAY = next(d for d in (TODAY + timedelta(days=n) for n in (1, 2)) if d.weekday() != SUNDAY)


@pytest.fixture
def say(tms, monkeypatch):
    with open_file() as db:
        case = open_case(db, tms.failures[0]).id
    stages.start(case)

    def say(text, **facts):
        monkeypatch.setattr(stages.understand, "read", lambda *_: (Facts(**facts), "read by the AI"))
        return stages.reply(case, text)
    return say


def test_it_books_first_and_then_opts_out(tms, say):
    assert say("come tomorrow evening and stop messaging me", wants=("new_slot", "stop"), day=DAY, slot="evening") == []
    assert [(awb, str(day), slot) for awb, day, slot in tms.bookings] == [("DLV1", str(DAY), "evening")]
    assert tms.shipments["DLV1"]["opted_out"] is True


@pytest.mark.parametrize("time", [{}, dict(zip(("day", "slot"), suggest(india_clock.now())))])  # the AI may repeat our own time
def test_a_yes_and_a_stop_in_one_message_books_our_slot_first(tms, say, time):
    assert say("yes ok, and then no more messages", wants=("yes", "stop"), **time) == []
    assert len(tms.bookings) == 1 and tms.shipments["DLV1"]["opted_out"] is True


@pytest.mark.parametrize("facts", [
    {"wants": ("new_slot", "stop"), "slot": "evening"},                                       # no day
    {"wants": ("new_slot", "stop"), "day": TODAY + timedelta(days=9), "slot": "evening"},  # too far ahead
    {"wants": ("discount", "stop")}])
def test_when_we_cannot_book_it_we_still_opt_out(tms, say, facts):
    assert say("stop messaging me", **facts) == []
    assert tms.bookings == [] and tms.shipments["DLV1"]["opted_out"] is True
