"""Shared by the Write-back tests: one open case on the fake TMS."""
import pytest

from app.conversation.suggest_answer import suggest
from app.foundation import india_clock
from app.foundation.handover_shapes import Address, Booking, Stop
from app.timeline.one_file import open_file


@pytest.fixture
def tms(pretend_tms, monkeypatch, tmp_path):
    """The fake TMS. c1 is a case about shipment DLV1. The TMS has it with our key."""
    monkeypatch.setenv("RECORDS_FILE", str(tmp_path / "records.db"))
    with open_file() as db:
        for case in ("c1", "c2"):
            db.execute("INSERT INTO cases (id, awb, brand, reason, language, stage, opened_at, offer_day, offer_slot) "
                       "VALUES (?, 'DLV1', 'Plum', 'ADDRESS_ISSUE', 'en', 'offered', 'now', '2026-12-24', 'morning')",
                       [case])
    return pretend_tms


@pytest.fixture
def jobs():
    day, _ = suggest(india_clock.now())
    return {"morning": Booking(awb="DLV1", day=day, slot="morning"),
            "evening": Booking(awb="DLV1", day=day, slot="evening"),
            "address": Address(awb="DLV1", line1="7 Secret Lane", landmark="Park", city="Mumbai", pincode="400013"),
            "far_address": Address(awb="DLV1", line1="7 Secret Lane", landmark="Park", city="Leh", pincode="194101"),
            "stop": Stop(awb="DLV1")}


def writes():
    with open_file() as db:
        return [dict(row) for row in db.execute("SELECT * FROM writes ORDER BY id")]
