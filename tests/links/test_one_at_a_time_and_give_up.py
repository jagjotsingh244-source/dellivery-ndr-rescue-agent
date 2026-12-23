"""One message at a time + Give up safely: the reply waits until it's booked or given up, and then tells the truth."""
import time

from app.channels import one_at_a_time
from app.conversation import stages
from app.intake.open_case import open_case
from app.timeline.one_file import open_file
from tests.write_back.save_first import writes


def test_the_reply_waits_for_the_end_and_a_later_yes_tries_again(tms):
    with open_file() as db:
        case = open_case(db, tms.failures[0]).id
    stages.start(case)
    tms.down, began = True, time.monotonic()
    assert "couldn't confirm" in one_at_a_time.reply(case, "yes")[0]
    assert time.monotonic() - began > 0.3 and [w["state"] for w in writes()] == ["gave_up"]  # it really tried until the end
    tms.down = False
    assert "is booked for" in one_at_a_time.reply(case, "yes")[0]  # not a copy: the first one was answered
    assert len(tms.bookings) == 1 and len(writes()) == 1
