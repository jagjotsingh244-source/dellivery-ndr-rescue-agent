"""Suggest an answer: every question offers a slot that a plain "yes" accepts, and only an allowed one."""
from datetime import date, datetime

import pytest

from app.conversation.suggest_answer import agreed, in_words, suggest, why_not_theirs
from app.foundation.handover_shapes import Facts
from app.foundation.india_clock import INDIA


def test_suggests_tomorrow_morning():
    tuesday = datetime(2026, 12, 22, 20, 0, tzinfo=INDIA)
    day, slot = suggest(tuesday)
    assert (day, slot) == (date(2026, 12, 23), "morning")
    assert in_words(day, slot, tuesday, "en") == "tomorrow, Wednesday morning"


def test_on_saturday_night_it_skips_sunday():
    saturday = datetime(2026, 12, 26, 22, 0, tzinfo=INDIA)
    day, slot = suggest(saturday)
    assert (day, slot) == (date(2026, 12, 28), "morning")
    assert in_words(day, slot, saturday, "en") == "Monday morning"


def test_the_same_time_in_the_customers_language():
    now = datetime(2026, 12, 23, 10, 0, tzinfo=INDIA)
    said = [in_words(date(2026, 12, 23), "evening", now, "hinglish"), in_words(date(2026, 12, 24), "morning", now, "hi"),
            in_words(date(2026, 12, 25), "afternoon", now, "ta")]
    assert said == ["aaj, Wednesday shaam", "कल, गुरुवार सुबह", "வெள்ளிக்கிழமை மதியம்"]


WEDNESDAY = datetime(2026, 12, 23, 10, 0, tzinfo=INDIA)


def test_it_offers_what_they_named_and_fills_in_the_other_half():
    assert suggest(WEDNESDAY, date(2026, 12, 25), "evening") == (date(2026, 12, 25), "evening")
    assert suggest(WEDNESDAY, None, "evening") == (date(2026, 12, 24), "evening")
    assert suggest(WEDNESDAY, date(2026, 12, 25), None) == (date(2026, 12, 25), "morning")
    assert suggest(WEDNESDAY, date(2026, 12, 23), None) == (date(2026, 12, 23), "afternoon")  # this morning has started


def test_the_nearest_one_when_it_is_not_allowed():
    saturday = datetime(2026, 12, 26, 10, 0, tzinfo=INDIA)
    assert suggest(saturday, date(2026, 12, 27), "evening") == (date(2026, 12, 28), "evening")  # Sunday, so Monday
    assert suggest(WEDNESDAY, date(2026, 12, 30), "evening") == (date(2026, 12, 26), "evening")  # too far, so the last day


def test_why_it_is_another_time():
    assert why_not_theirs(datetime(2026, 12, 24, 10, tzinfo=INDIA), date(2026, 12, 27), None) == "sunday"
    assert why_not_theirs(WEDNESDAY, date(2026, 12, 23), "morning") == "already_passed"
    assert why_not_theirs(WEDNESDAY, date(2026, 12, 23), None) is None  # the afternoon is still free
    assert why_not_theirs(WEDNESDAY, None, "evening") is None


OFFER = {"offer_day": "2026-12-24", "offer_slot": "morning"}
THURSDAY, FRIDAY = date(2026, 12, 24), date(2026, 12, 25)


@pytest.mark.parametrize("wants, day, slot, yes", [
    (("yes",), None, None, True),
    (("new_slot",), THURSDAY, "morning", False),            # our own time in their words, but nobody said yes
    (("yes", "new_slot"), THURSDAY, "morning", True),
    (("new_slot", "still_wants"), THURSDAY, "morning", False),
    (("yes", "what_time"), None, "morning", True),          # "yes, at 10?"
    (("what_time",), None, "morning", False),
    (("new_slot",), THURSDAY, None, False),                 # they named only half of it, so we ask
    (("new_slot",), None, "morning", False),
    (("yes", "new_slot"), FRIDAY, "morning", False),
    (("yes", "new_slot"), THURSDAY, "evening", False),
    (("no", "new_slot"), THURSDAY, "morning", False),       # "no, not tomorrow morning"
    (("no",), THURSDAY, "morning", False),
    (("new_slot", "prepaid"), THURSDAY, "morning", False),  # something else to do first
    (("still_wants",), None, None, False),
])
def test_only_a_clear_yes_to_our_own_time_is_a_yes(wants, day, slot, yes):
    assert agreed(OFFER, Facts(wants=wants, day=day, slot=slot)) is yes


def test_a_yes_with_our_own_time_in_it_books_at_once(customer):
    riya = customer()
    assert "is booked for tomorrow, Thursday morning" in riya.say("yes, tomorrow morning is good", "yes", "new_slot", day=THURSDAY, slot="morning")
    assert riya.booked == [(24, "morning")]


def test_their_first_wish_is_still_read_back_before_it_is_booked(customer):
    riya = customer()
    assert "Shall we come Friday evening" in riya.say("come friday evening", "new_slot", day=FRIDAY, slot="evening")
    assert riya.booked == []
    riya.say("yes, friday evening", "yes", "new_slot", day=FRIDAY, slot="evening")
    assert riya.booked == [(25, "evening")]


def test_naming_our_time_answers_only_the_question_about_the_time(customer):
    arjun = customer("COD_NOT_READY")
    assert arjun.say("kal subah bhejo", "new_slot", day=THURSDAY, slot="morning") and arjun.did == []
