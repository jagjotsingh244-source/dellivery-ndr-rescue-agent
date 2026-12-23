"""Shared by the Conversation tests: a customer who chats through our real code, with the fake TMS behind it."""
from datetime import datetime, timedelta

import pytest

from app.conversation import stages
from app.foundation import india_clock
from app.foundation.handover_shapes import Facts
from app.foundation.india_clock import INDIA
from app.intake.open_case import open_case
from app.timeline import event_log
from app.timeline.one_file import open_file

HOME = "Flat 12, Test Towers, Model Road, near City Bank, pincode 560034"  # made up
HOME_READ_BACK = "Flat 12, Test Towers, Model Road, City Bank, Bengaluru 560034"


class Customer:
    def __init__(self, tms, monkeypatch, awb, case_id):
        self.tms, self.awb, self.id, self._patch = tms, awb, case_id, monkeypatch
        self.first = " ".join(stages.start(case_id))

    def say(self, text, *wants, **time):
        """What we answer. `wants` is what the AI reads in it. No wants means the AI is down."""
        facts = (Facts(wants=wants, **time), "test") if wants else (None, "the AI gave no usable answer")
        self._patch.setattr(stages.understand, "read", lambda *_: facts)
        return " ".join(stages.reply(self.id, text))

    @property
    def shipment(self):
        return self.tms.shipments[self.awb]

    @property
    def did(self):
        """What the TMS did for this shipment, in order."""
        return [step["event"] for step in self.shipment["timeline"]]

    @property
    def booked(self):
        """Every booking the TMS got, as (day of December, slot)."""
        return [(int(day[-2:]), slot) for awb, day, slot in self.tms.bookings if awb == self.awb]

    def case(self):
        with open_file() as db:
            return dict(db.execute("SELECT * FROM cases WHERE id = ?", [self.id]).fetchone())

    def saved(self, who="agent"):
        with open_file() as db:
            return [m["text"] for m in db.execute("SELECT text FROM messages WHERE case_id = ? AND who = ? ORDER BY id", [self.id, who])]

    def steps(self):
        with open_file() as db:
            return [step["what"] for step in event_log.steps(db, self.awb)]


@pytest.fixture
def clock(monkeypatch):
    """Wednesday 23 December, 10 AM, until a test moves it."""
    class Clock:
        now = datetime(2026, 12, 23, 10, tzinfo=INDIA)

        def later(self, **time):
            self.now += timedelta(**time)
    clock = Clock()
    monkeypatch.setattr(india_clock, "now", lambda: clock.now)
    return clock


@pytest.fixture
def customer(tms, clock, monkeypatch):
    """customer("ADDRESS_ISSUE") opens a chat. The same awb again is a second chat about the same shipment."""
    tms.now = lambda: clock.now

    def open_chat(reason="CUSTOMER_NOT_REACHABLE", awb="DLV9", brand="Plum", language="en"):
        failed = next((f for f in tms.failures if f["awb"] == awb), None) or tms.add(awb, reason, language)
        failed["brand"] = brand
        with open_file() as db:
            case_id = open_case(db, failed).id
        return Customer(tms, monkeypatch, awb, case_id)
    return open_chat
