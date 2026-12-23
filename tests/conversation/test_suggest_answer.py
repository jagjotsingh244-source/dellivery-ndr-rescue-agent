"""Suggest an answer: every question offers a slot that a plain "yes" accepts, and only an allowed one."""
from datetime import date, datetime

from app.conversation.suggest_answer import in_words, suggest, why_not_theirs
from app.foundation.india_clock import INDIA


def test_suggests_tomorrow_morning():
    tuesday = datetime(2026, 12, 22, 20, 0, tzinfo=INDIA)
    day, slot = suggest(tuesday)
    assert (day, slot) == (date(2026, 12, 23), "morning")
    assert in_words(day, slot, tuesday, "en") == "tomorrow morning"


def test_on_saturday_night_it_skips_sunday():
    saturday = datetime(2026, 12, 26, 22, 0, tzinfo=INDIA)
    day, slot = suggest(saturday)
    assert (day, slot) == (date(2026, 12, 28), "morning")
    assert in_words(day, slot, saturday, "en") == "Monday morning"


def test_the_same_time_in_the_customers_language():
    now = datetime(2026, 12, 23, 10, 0, tzinfo=INDIA)
    said = [in_words(date(2026, 12, 23), "evening", now, "hinglish"), in_words(date(2026, 12, 24), "morning", now, "hi"),
            in_words(date(2026, 12, 25), "afternoon", now, "ta")]
    assert said == ["aaj shaam", "कल सुबह", "வெள்ளிக்கிழமை மதியம்"]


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
