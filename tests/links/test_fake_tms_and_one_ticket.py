"""Fake TMS + One ticket per decision: 200 bookings through a TMS that keeps losing its answers."""
from concurrent.futures import ThreadPoolExecutor

import pytest

from app.conversation.suggest_answer import suggest
from app.foundation import india_clock
from app.foundation.handover_shapes import Booking
from app.timeline.one_file import open_file
from app.tms_client import speed_limit
from app.tms_client.retry import call
from app.tms_client.right_key import TmsSaidNo
from app.write_back import right_order


@pytest.fixture
def shipments(pretend_tms, monkeypatch, tmp_path):
    """200 failed deliveries, and a TMS that fails 15% of calls and loses 15% of its answers."""
    monkeypatch.setenv("RECORDS_FILE", str(tmp_path / "records.db"))
    monkeypatch.setattr(speed_limit, "LIVE", 10_000)  # 200 at 30 a minute would take 7 minutes
    pretend_tms.calls_a_minute = None
    pretend_tms.error_rate = pretend_tms.lost_rate = 0.15
    awbs = [pretend_tms.add()["awb"] for _ in range(200)]
    with open_file() as db:
        db.executemany("INSERT INTO cases (id, awb, brand, reason, language, stage, opened_at) "
                       "VALUES (?, ?, 'Plum', 'ADDRESS_ISSUE', 'en', 'offered', 'now')", [(a, a) for a in awbs])
    return awbs


def test_200_decisions_are_exactly_200_bookings(shipments, pretend_tms):
    day, slot = suggest(india_clock.now())

    def book(awb):
        while not right_order.do(awb, [Booking(awb=awb, day=day, slot=slot)]).done:
            pass  # we gave up, so the customer says yes again
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(book, shipments))
    assert sorted(awb for awb, _, _ in pretend_tms.bookings) == sorted(shipments)


def test_without_tickets_the_same_tms_would_book_twice(shipments, pretend_tms):
    """Proves the test above is a real one: this TMS does punish a retry without a ticket."""
    day, slot = suggest(india_clock.now())
    for awb in shipments:
        while True:
            try:
                call("k", "POST", f"/v1/shipments/{awb}/reattempt", {"date": day.isoformat(), "slot": slot})
                break
            except (TmsSaidNo, OSError):
                pass  # sent again, with nothing to show it is the same request
    assert len(pretend_tms.bookings) > 200
