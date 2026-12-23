"""Shared by the Write-back tests: two open cases, jobs to do for them, and what was saved."""
import pytest

from app.conversation.suggest_answer import suggest
from app.foundation import india_clock
from app.foundation.handover_shapes import Address, Booking, Stop
from app.timeline.one_file import open_file


@pytest.fixture
def jobs(tms):
    """c1 and c2 are both about shipment DLV1. Each job is one thing a customer can ask for."""
    with open_file() as db:
        for case in ("c1", "c2"):
            db.execute("INSERT INTO cases (id, awb, brand, reason, language, stage, opened_at) "
                       "VALUES (?, 'DLV1', 'Plum', 'ADDRESS_ISSUE', 'en', 'offered', 'now')", [case])
    day, _ = suggest(india_clock.now())
    return {"morning": Booking(awb="DLV1", day=day, slot="morning"),
            "evening": Booking(awb="DLV1", day=day, slot="evening"),
            "address": Address(awb="DLV1", line1="7 Secret Lane", landmark="Park", city="Mumbai", pincode="400013"),
            "far_address": Address(awb="DLV1", line1="7 Secret Lane", landmark="Park", city="Leh", pincode="194101"),
            "stop": Stop(awb="DLV1")}


def writes():
    with open_file() as db:
        return [dict(row) for row in db.execute("SELECT * FROM writes ORDER BY id")]
