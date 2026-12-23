"""Look on a timer + 30 calls a minute: background reading waits, and always leaves room for live chats."""
import time

import pytest

from app.intake import timer
from app.tms_client import speed_limit


def test_a_look_never_takes_the_calls_kept_for_live_chats(pretend_tms, tmp_path, monkeypatch):
    monkeypatch.setenv("RECORDS_FILE", str(tmp_path / "records.db"))
    for _ in range(1200):  # more pages than background reading may ask for in one minute
        pretend_tms.add()
    with pytest.raises(TimeoutError):
        timer.look()
    assert len(speed_limit._sent["our-key"]) == speed_limit.BACKGROUND
    speed_limit.wait_for_turn("our-key", time.monotonic())  # a live chat still gets through at once
