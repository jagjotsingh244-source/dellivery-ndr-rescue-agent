"""Save before sending: a restart in the middle can't lose a booking or repeat it."""
import sqlite3
from datetime import timedelta

import pytest

from app.conversation import stages
from app.foundation.handover_shapes import Prepaid, Return
from app.timeline.event_log import steps
from app.timeline.one_file import open_file
from app.write_back import right_order, save_first
from tests.write_back.save_first import writes


class PowerCut(BaseException):
    """Nothing in our code can catch this, just like a real one."""


@pytest.fixture
def power_cut(monkeypatch):
    """Cuts the power before the TMS hears from us, or after it has done the work."""
    def cut(when, case, jobs):
        real = save_first.call

        def call(*args, **kwargs):
            assert writes()[-1]["state"] == "waiting"  # already saved when the call goes out
            if when == "after":
                real(*args, **kwargs)
            raise PowerCut
        with monkeypatch.context() as m:
            m.setattr(save_first, "call", call)
            with pytest.raises(PowerCut):
                right_order.do(case, jobs)
    return cut


@pytest.mark.parametrize("when", ["before", "after"])
def test_after_a_restart_it_is_booked_once_and_the_customer_is_told(tms, jobs, power_cut, when):
    power_cut(when, "c1", [jobs["morning"]])
    stages.after_restart(save_first.unfinished())
    assert len(tms.bookings) == 1 and [w["state"] for w in writes()] == ["done"]
    with open_file() as db:
        said = [m["text"] for m in db.execute("SELECT text FROM messages")]
    assert len(said) == 1 and "is booked for" in said[0]
    assert save_first.unfinished() == {}


def test_a_slot_that_passed_while_we_were_down_goes_to_a_person(tms, jobs, power_cut):
    old = jobs["morning"].model_copy(update={"day": jobs["morning"].day - timedelta(days=5)})
    power_cut("before", "c1", [old])
    stages.after_restart(save_first.unfinished())
    assert tms.bookings == [] and writes()[0]["reason"] == "already_passed"
    with open_file() as db:
        assert "couldn't confirm" in db.execute("SELECT text FROM messages").fetchone()["text"]


def test_a_decision_that_was_replaced_does_not_come_back(tms, jobs, power_cut):
    power_cut("before", "c1", [jobs["morning"]])
    right_order.do("c1", [jobs["evening"]])
    stages.after_restart(save_first.unfinished())
    assert [slot for _, _, slot in tms.bookings] == ["evening"]


def test_the_address_waits_until_it_is_sent_then_it_is_wiped(tms, jobs, power_cut):
    power_cut("before", "c1", [jobs["address"]])
    assert "7 Secret Lane" in writes()[0]["body"]
    stages.after_restart(save_first.unfinished())
    assert tms.shipments["DLV1"]["address"]["line1"] == "7 Secret Lane" and writes()[0]["body"] is None
    with open_file() as db:
        assert "Secret" not in str(steps(db, "DLV1"))


def test_the_new_release_keeps_the_tickets_of_step_1(tmp_path):
    path = tmp_path / "old.db"
    with sqlite3.connect(path) as db:
        db.executescript("""CREATE TABLE cases (id TEXT PRIMARY KEY, awb TEXT NOT NULL, brand TEXT NOT NULL,
            reason TEXT NOT NULL, language TEXT NOT NULL, stage TEXT NOT NULL, opened_at TEXT NOT NULL,
            offer_day TEXT, offer_slot TEXT);
            CREATE TABLE tickets (id INTEGER PRIMARY KEY, case_id TEXT NOT NULL REFERENCES cases (id),
            day TEXT NOT NULL, slot TEXT NOT NULL, ticket TEXT NOT NULL UNIQUE, at TEXT NOT NULL);
            INSERT INTO cases VALUES ('a', 'A', 'Plum', 'ADDRESS_ISSUE', 'en', 'booked', 'now', NULL, NULL),
                                     ('b', 'B', 'Plum', 'ADDRESS_ISSUE', 'en', 'offered', 'now', NULL, NULL);
            INSERT INTO tickets VALUES (1, 'a', '2026-12-24', 'morning', 't-a', 'now'),
                                       (2, 'b', '2026-12-24', 'evening', 't-b', 'now');""")
    db.close()
    from app.write_back.one_ticket import ticket_for
    for _ in range(2):  # opening it again changes nothing
        with open_file(path) as db:
            assert [tuple(r) for r in db.execute("SELECT ticket, state FROM writes")][0] == ("t-a", "done")
            assert ticket_for(db, "b", "reattempt", {"date": "2026-12-24", "slot": "evening"}) == "t-b"


@pytest.mark.parametrize("when", ["before", "after"])
@pytest.mark.parametrize("job, event, says", [(Prepaid(awb="DLV1"), "PAYMENT_LINK_SENT", "https://pay"),
                                              (Return(awb="DLV1"), "RTO_CONFIRMED", "back to the seller")])
def test_a_switch_and_a_return_also_survive_a_restart(tms, jobs, power_cut, job, event, says, when):
    power_cut(when, "c1", [job])
    stages.after_restart(save_first.unfinished())
    assert [step["event"] for step in tms.shipments["DLV1"]["timeline"]] == [event]  # done once
    with open_file() as db:
        assert says in db.execute("SELECT text FROM messages").fetchone()["text"]
    assert save_first.unfinished() == {}


def test_a_booking_from_before_the_return_is_never_sent(tms, jobs, power_cut):
    power_cut("before", "c1", [jobs["morning"]])
    power_cut("before", "c1", [Return(awb="DLV1")])
    stages.after_restart(save_first.unfinished())
    assert tms.bookings == [] and tms.shipments["DLV1"]["status"] == "RTO_CONFIRMED"
    assert {w["action"]: w["reason"] for w in writes()} == {"reattempt": "going_back", "rto": None}
    assert save_first.unfinished() == {}


def test_an_address_is_also_wiped_when_we_give_up_or_when_a_newer_one_takes_over(tms, jobs, power_cut):
    power_cut("before", "c1", [jobs["address"]])
    right_order.do("c1", [jobs["far_address"]])  # the TMS refuses this one
    assert [(w["state"], w["reason"], w["body"]) for w in writes()] == [
        ("gave_up", "replaced", None), ("gave_up", "pincode_not_served", None)]
