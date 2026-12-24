"""Chat and timeline + Try again: opening a delivery asks the TMS again after an error, but never takes a waiting customer's calls."""
import pytest
from fastapi import HTTPException, Response

from app.ops_console import chat_and_timeline
from app.timeline.one_file import open_file
from app.tms_client import speed_limit


def open_page(case):
    with open_file() as db:
        number = db.execute("SELECT rowid FROM cases WHERE id = ?", [case.id]).fetchone()[0]
    return chat_and_timeline.customer(number, Response())


def test_one_error_from_the_tms_is_not_seen_by_the_desk(customer, tms):
    riya = customer()
    tms.errors = 1
    assert open_page(riya)["address"] == "1 Test Road, Mumbai 400013"


def test_opening_pages_leaves_the_last_calls_for_customers(customer, tms, monkeypatch):
    riya = customer()
    monkeypatch.setattr(chat_and_timeline, "WAIT", 0.2)
    opened = 0
    with pytest.raises(HTTPException) as refused:
        for _ in range(speed_limit.LIVE):
            open_page(riya)
            opened += 1
    assert refused.value.status_code == 503 and 0 < opened <= speed_limit.BACKGROUND
    speed_limit.wait_for_turn("our-key", 0)  # a customer still gets a turn at once
