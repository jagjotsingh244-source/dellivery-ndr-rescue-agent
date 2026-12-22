"""One ticket per decision: a retry reuses the number, a new decision gets a new one."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date

import pytest

from app.foundation.handover_shapes import Booking
from app.timeline.event_log import steps
from app.timeline.one_file import open_file
from app.tms_client.right_key import save_judge_key
from app.write_back import one_ticket

MORNING = Booking(awb="DLV1", day=date(2026, 12, 24), slot="morning")
EVENING = Booking(awb="DLV1", day=date(2026, 12, 24), slot="evening")


@pytest.fixture
def sent(tmp_path, monkeypatch):
    """Every call that went out, as (key, slot, ticket)."""
    monkeypatch.setenv("RECORDS_FILE", str(tmp_path / "records.db"))
    with open_file() as db:
        for case in ("c1", "c2"):
            db.execute("INSERT INTO cases (id, awb, brand, reason, language, stage, opened_at) "
                       "VALUES (?, 'DLV1', 'Plum', 'ADDRESS_ISSUE', 'en', 'offered', 'now')", [case])
        save_judge_key(db, "c2", "judge-key")
    calls = []

    def call(key, method, path, body, ticket):
        with open_file() as db:  # the ticket must already be saved when the call goes out
            assert db.execute("SELECT 1 FROM tickets WHERE ticket = ?", [ticket]).fetchone()
        assert (method, path, body["date"]) == ("POST", "/v1/shipments/DLV1/reattempt", "2026-12-24")
        calls.append((key, body["slot"], ticket))
        if len(calls) == 1 and lost:
            raise TimeoutError("the reply got lost")
    lost = []
    monkeypatch.setattr(one_ticket, "call", call)
    calls_and_lost = calls, lost
    return calls_and_lost


def test_when_the_reply_gets_lost_the_retry_uses_the_same_ticket(sent):
    calls, lost = sent
    lost.append(True)
    with pytest.raises(TimeoutError):
        one_ticket.book("c1", MORNING)
    one_ticket.book("c1", MORNING)
    assert calls[0] == calls[1]


def test_every_new_decision_gets_a_new_ticket(sent):
    calls, _ = sent
    for booking in (MORNING, EVENING, MORNING):  # changes their mind, then changes back
        one_ticket.book("c1", booking)
    assert len({ticket for _, _, ticket in calls}) == 3


def test_twenty_taps_at_once_are_still_one_ticket(sent):
    calls, _ = sent
    with ThreadPoolExecutor(20) as pool:
        list(pool.map(lambda _: one_ticket.book("c1", MORNING), range(20)))
    assert len(calls) == 20 and len({ticket for _, _, ticket in calls}) == 1


def test_two_chats_never_share_a_ticket_or_a_key(sent):
    calls, _ = sent
    one_ticket.book("c1", MORNING)
    one_ticket.book("c2", MORNING)
    assert [key for key, _, _ in calls] == ["our-key", "judge-key"]
    assert calls[0][2] != calls[1][2]


def test_the_timeline_shows_the_booking(sent):
    one_ticket.book("c1", MORNING)
    with open_file() as db:
        assert [s["what"] for s in steps(db, "DLV1")] == ["sending 2026-12-24 morning", "booked 2026-12-24 morning"]
