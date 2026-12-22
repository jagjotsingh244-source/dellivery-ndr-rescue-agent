"""Every step, in order: saved with its box and reason, and never changed or deleted."""
import sqlite3

import pytest

from app.foundation.handover_shapes import Event
from app.timeline.event_log import save, steps
from app.timeline.one_file import open_file


def step(awb, box, what):
    return Event(awb=awb, box=box, what=what, why="because")


@pytest.fixture
def path(tmp_path):
    return tmp_path / "records.db"


def test_the_desk_sees_one_shipments_steps_in_order(path):
    with open_file(path) as db:
        save(db, step("DLV1", "understand", "said yes"))
        save(db, step("DLV2", "intake", "case opened"))
        save(db, step("DLV1", "decide", "slot allowed"))
    with open_file(path) as db:
        got = steps(db, "DLV1")
    assert [(s["box"], s["what"], s["why"]) for s in got] == [
        ("understand", "said yes", "because"), ("decide", "slot allowed", "because")]
    assert got[0]["at"].endswith("+05:30")  # India time


@pytest.mark.parametrize("cheat", ["UPDATE events SET what = 'nothing went wrong'", "DELETE FROM events",
                                   "REPLACE INTO events SELECT id, awb, box, 'all fine', why, at FROM events"])
def test_old_steps_cannot_be_changed_or_deleted(path, cheat):
    with open_file(path) as db:
        save(db, step("DLV1", "write_back", "booked the wrong slot"))
    with pytest.raises(sqlite3.IntegrityError, match="never changed"):
        with open_file(path) as db:
            db.execute(cheat)
    with open_file(path) as db:
        assert [s["what"] for s in steps(db, "DLV1")] == ["booked the wrong slot"]
