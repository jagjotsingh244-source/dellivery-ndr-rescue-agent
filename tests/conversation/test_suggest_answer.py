"""Suggest an answer: every question offers a slot that a plain "yes" accepts, and only an allowed one."""
from datetime import date, datetime

from app.conversation.suggest_answer import in_words, suggest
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
