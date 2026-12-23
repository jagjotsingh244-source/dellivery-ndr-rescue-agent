"""30 calls a minute: one count for each key, and live chats go first."""
from concurrent.futures import ThreadPoolExecutor

import pytest

from app.tms_client import speed_limit
from app.tms_client.speed_limit import wait_for_turn


@pytest.fixture
def clock(monkeypatch):
    """A clock we move by hand. Sleeping moves it forward at once."""
    class Clock:
        now = 1000.0

        def monotonic(self):
            return self.now

        def sleep(self, seconds):
            self.now += seconds
    clock = Clock()
    monkeypatch.setattr(speed_limit, "time", clock)
    return clock


def test_the_31st_call_waits_until_the_first_is_a_minute_old(clock):
    for _ in range(30):
        wait_for_turn("k", clock.now + 100)
    assert clock.now == 1000
    wait_for_turn("k", clock.now + 100)
    assert clock.now == 1060


def test_never_more_than_30_in_any_minute(clock):
    times = []
    for i in range(200):
        wait_for_turn("k", clock.now + 100, live=i % 3 > 0)
        times.append(clock.now)
        clock.now += 0.7
    assert all(late - early >= 60 - 1e-6 for early, late in zip(times, times[30:]))


def test_background_reading_leaves_ten_calls_for_live_chats(clock):
    for _ in range(20):
        wait_for_turn("k", clock.now, live=False)
    with pytest.raises(TimeoutError):
        wait_for_turn("k", clock.now + 59, live=False)
    for _ in range(10):
        wait_for_turn("k", clock.now)  # a customer doesn't wait at all
    assert clock.now == 1000


def test_each_key_has_its_own_30(clock):
    for key in ("ours", "judge"):
        for _ in range(30):
            wait_for_turn(key, clock.now)
    assert clock.now == 1000


def test_it_says_at_once_when_the_wait_would_be_too_long(clock):
    for _ in range(30):
        wait_for_turn("secret-key", clock.now)
    with pytest.raises(TimeoutError) as error:
        wait_for_turn("secret-key", clock.now + 25)
    assert clock.now == 1000 and "secret-key" not in repr(error.value)


def test_fifty_chats_at_once_still_get_only_30():
    def ask(_):
        try:
            return wait_for_turn("k", 0) is None
        except TimeoutError:
            return False
    with ThreadPoolExecutor(50) as pool:
        assert sum(pool.map(ask, range(50))) == 30
