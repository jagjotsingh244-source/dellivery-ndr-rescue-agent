"""Suggest an answer + Dates and slots: it only ever suggests a slot that's allowed."""
from datetime import datetime, timedelta

import pytest

from app.conversation.suggest_answer import suggest
from app.decide.dates_slots import why_not
from app.foundation.india_clock import INDIA


@pytest.mark.parametrize("hours", range(0, 24 * 8, 5))
def test_whatever_it_suggests_is_allowed(hours):
    now = datetime(2026, 12, 21, tzinfo=INDIA) + timedelta(hours=hours)
    for day in [None, *(now.date() + timedelta(days=n) for n in range(8))]:
        for slot in (None, "morning", "afternoon", "evening"):
            assert why_not(*suggest(now, day, slot), now) is None
