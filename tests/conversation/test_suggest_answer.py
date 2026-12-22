"""Suggest an answer: every question offers a slot that a plain "yes" accepts, and only an allowed one."""
from datetime import date, datetime

from app.conversation.suggest_answer import in_words, suggest
from app.foundation.india_clock import INDIA


def test_suggests_tomorrow_morning():
    tuesday = datetime(2026, 12, 22, 20, 0, tzinfo=INDIA)
    day, slot = suggest(tuesday)
    assert (day, slot) == (date(2026, 12, 23), "morning")
    assert in_words(day, slot, tuesday) == "tomorrow morning"


def test_on_saturday_night_it_skips_sunday():
    saturday = datetime(2026, 12, 26, 22, 0, tzinfo=INDIA)
    day, slot = suggest(saturday)
    assert (day, slot) == (date(2026, 12, 28), "morning")
    assert in_words(day, slot, saturday) == "on Monday morning"
