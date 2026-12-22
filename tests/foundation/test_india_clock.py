"""India clock: one time for every box, always India's, whatever the server is set to."""
import time
from datetime import date, datetime, timedelta, timezone

import pytest

from app.foundation import india_clock


def test_at_2am_in_india_tomorrow_is_the_25th_not_the_24th():
    server_says = datetime(2026, 12, 23, 20, 30, tzinfo=timezone.utc)
    here = india_clock.in_india(server_says)
    assert (here.hour, here.date()) == (2, date(2026, 12, 24))
    assert here.date() + timedelta(days=1) == date(2026, 12, 25)
    assert server_says.date() + timedelta(days=1) == date(2026, 12, 24)  # what a UTC clock would book


@pytest.mark.parametrize("server_zone", ["UTC", "America/New_York", "Asia/Kolkata"])
def test_now_is_india_time_whatever_the_server_is_set_to(monkeypatch, server_zone):
    monkeypatch.setenv("TZ", server_zone)
    time.tzset()
    try:
        now = india_clock.now()
        assert now.utcoffset() == timedelta(hours=5, minutes=30)
        assert abs(now - datetime.now(timezone.utc)) < timedelta(seconds=5)
    finally:
        monkeypatch.undo()
        time.tzset()


def test_a_time_with_no_zone_is_refused():
    with pytest.raises(ValueError, match="time zone"):
        india_clock.in_india(datetime(2026, 12, 24, 2, 0))
