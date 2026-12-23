"""One ticket per decision + 30 calls a minute: a booking goes out even when background reading is waiting."""
import json
import time

import pytest

from app.tms_client.speed_limit import wait_for_turn

DOOR = "/api/eval/conversations"


def test_a_booking_does_not_wait_behind_background_reading(site, pretend_tms):
    chat = json.loads(site(DOOR, {"awb": "DLV1", "tms_api_key": "judge-key"})[1])["conversation_id"]
    with pytest.raises(TimeoutError):
        while True:
            wait_for_turn("judge-key", time.monotonic(), live=False)
    assert site(f"{DOOR}/{chat}/messages", {"text": "yes"})[0] == 200
    assert len(pretend_tms.bookings) == 1
