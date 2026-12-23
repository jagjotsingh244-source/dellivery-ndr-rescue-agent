"""Start within 30 minutes + India clock: the TMS writes UTC, we keep India time, and 30 minutes stay 30 minutes."""
from datetime import datetime, timezone

import pytest

from app.foundation import india_clock
from app.intake.open_case import open_case
from app.intake.start_in_time import is_late
from app.timeline.one_file import open_file


@pytest.mark.parametrize("minute, late", [(29, False), (31, True)])
def test_a_utc_time_from_the_tms_is_measured_right(pretend_tms, tmp_path, monkeypatch, minute, late):
    failure = {**pretend_tms.failures[0], "attempted_at": "2026-12-22T19:00:00.000Z"}  # 12:30 AM in India
    now = india_clock.in_india(datetime(2026, 12, 22, 19, minute, tzinfo=timezone.utc))
    monkeypatch.setattr(india_clock, "now", lambda: now)
    with open_file(tmp_path / "records.db") as db:
        open_case(db, failure)
        assert is_late(db.execute("SELECT * FROM cases").fetchone()) is late
