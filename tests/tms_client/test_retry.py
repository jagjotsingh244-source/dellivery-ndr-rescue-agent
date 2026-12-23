"""Try again, slower each time: for errors, no answer and "too many calls", but not for a real no."""
import pytest

from app.tms_client import retry, right_key, speed_limit
from app.tms_client.right_key import TmsSaidNo

BROKEN, NO_ANSWER = TmsSaidNo(500, {}), TimeoutError("no answer")


@pytest.fixture
def tms(monkeypatch):
    """tms(problems...) fails like that, then works. Time is ours, so waits are exact and instant."""
    class Clock:
        now = 1000.0
        waits = []

        def monotonic(self):
            return self.now

        def sleep(self, seconds):
            self.waits.append(seconds)
            self.now += seconds
    clock, calls = Clock(), []
    clock.waits, clock.calls = [], calls
    monkeypatch.setattr(retry, "time", clock)
    monkeypatch.setattr(speed_limit, "time", clock)
    monkeypatch.setattr(retry, "FIRST_WAIT", 0.5)
    monkeypatch.setattr(retry, "GIVE_UP_AFTER", {"live": 25, "background": 90})

    def set_up(*problems, forever=None):
        left = list(problems)

        def call(key, method, path, body, ticket, timeout):
            calls.append((path, ticket, timeout))
            problem = left.pop(0) if left else forever
            if problem:
                raise problem
            return "ok"
        monkeypatch.setattr(right_key, "call", call)
        return clock
    return set_up


def test_each_wait_is_longer_and_the_ticket_stays_the_same(tms):
    clock = tms(BROKEN, NO_ANSWER, BROKEN, NO_ANSWER)
    assert retry.call("k", "POST", "/book", {}, "t1") == "ok"
    assert clock.waits == [0.5, 1, 2, 4]
    assert {ticket for _, ticket, _ in clock.calls} == {"t1"}


@pytest.mark.parametrize("live, seconds", [(True, 25), (False, 90)])
def test_it_gives_up_in_time_with_the_last_problem(tms, live, seconds):
    clock = tms(forever=BROKEN)
    with pytest.raises(TmsSaidNo):
        retry.call("k", "GET", "/read", live=live)
    assert len(clock.calls) > 3 and clock.now <= 1000 + seconds


def test_the_last_call_may_not_run_past_the_time_limit(tms):
    clock = tms(BROKEN, BROKEN, BROKEN, BROKEN, BROKEN)
    retry.call("k", "GET", "/read")
    assert clock.now + clock.calls[-1][2] <= 1025


def test_too_many_calls_waits_as_long_as_the_tms_says(tms):
    clock = tms(TmsSaidNo(429, {}, wait=7))
    assert retry.call("k", "POST", "/no-ticket") == "ok" and clock.waits == [7]


@pytest.mark.parametrize("status", [400, 401, 404, 409, 422])
def test_a_real_no_is_not_asked_again(tms, status):
    clock = tms(TmsSaidNo(status, {}))
    with pytest.raises(TmsSaidNo):
        retry.call("k", "POST", "/book", {}, "t1")
    assert len(clock.calls) == 1


@pytest.mark.parametrize("problem", [BROKEN, NO_ANSWER])
def test_a_write_without_a_ticket_is_never_sent_twice(tms, problem):
    clock = tms(problem)
    with pytest.raises((TmsSaidNo, OSError)):
        retry.call("k", "POST", "/book", {})
    assert len(clock.calls) == 1


def test_every_retry_counts_as_a_call(tms):
    tms(BROKEN, BROKEN)
    retry.call("k", "GET", "/read")
    assert len(speed_limit._sent["k"]) == 3
