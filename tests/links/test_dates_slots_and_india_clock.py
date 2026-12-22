"""Dates and slots + India clock: "today" and "already passed" come from India's time, not the server's."""
from datetime import date, datetime, timezone

from app.decide.dates_slots import why_not
from app.foundation.india_clock import in_india


def test_at_2am_in_india_the_day_the_server_still_calls_today_has_passed():
    server_says = datetime(2026, 12, 22, 20, 30, tzinfo=timezone.utc)  # 2 AM on the 23rd in India
    assert why_not(date(2026, 12, 22), "evening", in_india(server_says)) == "already_passed"
    assert why_not(date(2026, 12, 26), "morning", in_india(server_says)) is None  # 3 days ahead
