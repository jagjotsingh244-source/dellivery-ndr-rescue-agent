"""Try again + One ticket per decision: every retry carries the same ticket, so it books once."""
import json

import pytest

DOOR = "/api/eval/conversations"


@pytest.mark.parametrize("trouble", ["errors", "lost"])
def test_one_yes_is_one_booking_even_when_the_tms_stumbles(site, pretend_tms, trouble):
    chat = json.loads(site(DOOR, {"awb": "DLV1", "tms_api_key": "judge-key"})[1])["conversation_id"]
    setattr(pretend_tms, trouble, 2)
    status, answer, _ = site(f"{DOOR}/{chat}/messages", {"text": "yes"})  # said once
    assert status == 200 and "is booked for" in answer
    assert len(pretend_tms.bookings) == 1 and getattr(pretend_tms, trouble) == 0
