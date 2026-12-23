"""One ticket per decision: a retry reuses the number, a new decision gets a new one."""
from concurrent.futures import ThreadPoolExecutor

from app.timeline.event_log import steps
from app.timeline.one_file import open_file
from app.tms_client.right_key import save_judge_key
from app.write_back import right_order
from tests.write_back.save_first import writes


def tickets():
    return [w["ticket"] for w in writes()]


def test_when_we_gave_up_the_next_yes_uses_the_same_ticket(tms, jobs):
    tms.down = True
    assert not right_order.do("c1", [jobs["morning"]]).done
    tms.down = False
    assert right_order.do("c1", [jobs["morning"]]).done
    assert len(tickets()) == 1 and len(tms.bookings) == 1


def test_every_new_decision_gets_a_new_ticket(tms, jobs):
    for slot in ("morning", "evening", "morning"):  # changes their mind, then changes back
        assert right_order.do("c1", [jobs[slot]]).done
    assert len(set(tickets())) == 3 and [b[2] for b in tms.bookings] == ["morning", "evening", "morning"]


def test_twenty_taps_at_once_are_still_one_ticket(tms, jobs):
    with ThreadPoolExecutor(20) as pool:
        assert all(r.done for r in pool.map(lambda _: right_order.do("c1", [jobs["morning"]]), range(20)))
    assert len(tickets()) == 1 and len(tms.bookings) == 1


def test_two_chats_never_share_a_ticket_or_a_key(tms, jobs):
    with open_file() as db:
        save_judge_key(db, "c2", "judge-key")
    for case in ("c1", "c2"):
        right_order.do(case, [jobs["morning"]])
    assert tms.keys == {"Bearer our-key", "Bearer judge-key"} and len(set(tickets())) == 2


def test_the_timeline_shows_the_booking(tms, jobs):
    right_order.do("c1", [jobs["morning"]])
    day = jobs["morning"].day
    with open_file() as db:
        assert [s["what"] for s in steps(db, "DLV1")] == [f"sending {day} morning", f"done: {day} morning"]
