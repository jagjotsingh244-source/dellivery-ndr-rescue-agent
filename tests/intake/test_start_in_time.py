"""Start within 30 minutes: on time first, late ones after, and the desk sees which were late."""
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest

from app.conversation import stages
from app.foundation import india_clock
from app.intake.open_case import open_case
from app.intake.start_in_time import is_late, start_waiting
from app.timeline.one_file import open_file


def failed(tms, awb, minutes_ago, judge_key=None):
    failure = tms.add(awb)
    failure["attempted_at"] = (india_clock.now() - timedelta(minutes=minutes_ago)).isoformat()
    with open_file() as db:
        return open_case(db, failure, judge_key).id


def cases():
    with open_file() as db:
        return db.execute("SELECT * FROM cases ORDER BY started_at").fetchall()


def test_those_we_can_reach_in_time_go_first(tms):
    for awb, minutes in (("LATE", 90), ("JUST_FAILED", 1), ("ALMOST_LATE", 28)):
        failed(tms, awb, minutes)
    start_waiting()
    assert [(c["awb"], is_late(c)) for c in cases()] == [("ALMOST_LATE", False), ("JUST_FAILED", False), ("LATE", True)]


@pytest.mark.parametrize("minutes, late", [(29, False), (31, True)])
def test_a_case_nobody_started_becomes_late_after_30_minutes(tms, minutes, late):
    failed(tms, "WAITING", minutes)
    assert is_late(cases()[0]) is late


def test_started_in_time_stays_in_time(tms, monkeypatch):
    failed(tms, "DLV9", 10)
    start_waiting()
    tomorrow = india_clock.now() + timedelta(days=1)
    monkeypatch.setattr(india_clock, "now", lambda: tomorrow)
    assert is_late(cases()[0]) is False


def test_starting_the_same_chat_ten_times_sends_one_first_message(tms):
    case = failed(tms, "DLV9", 1)
    with ThreadPoolExecutor(10) as pool:
        answers = list(pool.map(lambda _: stages.start(case), range(10)))
    assert len({a[0] for a in answers}) == 1
    with open_file() as db:
        assert db.execute("SELECT COUNT(*) FROM messages").fetchone()[0] == 1


def test_the_judges_chats_are_left_to_the_test_door(tms):
    failed(tms, "THEIRS", 1, judge_key="judge-key")
    start_waiting()
    assert cases()[0]["stage"] == "new"
