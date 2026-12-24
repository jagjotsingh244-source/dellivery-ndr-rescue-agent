"""Returns + Change of mind: until the return is sent they can still change their mind, and after it nobody can."""
from datetime import date

import pytest


@pytest.mark.parametrize("wants", [("no",), ("still_wants",)])
def test_a_booking_survives_a_return_that_was_not_confirmed(customer, wants):
    riya = customer()
    riya.say("yes", "yes")
    riya.say("send it back", "return")
    assert "already booked for tomorrow, Thursday morning" in riya.say("no, I want it", *wants)
    assert riya.did == ["REATTEMPT_SCHEDULED"]


def test_instead_of_a_return_they_can_still_choose_another_time(customer):
    riya = customer()
    riya.say("yes", "yes")
    riya.say("send it back", "return")
    assert "Shall we come Friday evening?" in riya.say("or come friday evening", "new_slot", day=date(2026, 12, 25), slot="evening")
    riya.say("yes", "yes")
    assert riya.booked == [(24, "morning"), (25, "evening")] and "RTO_CONFIRMED" not in riya.did


def test_after_the_yes_it_is_too_late(customer):
    riya = customer()
    for text, want in (("yes", "yes"), ("send it back", "return"), ("yes", "yes")):
        riya.say(text, want)
    assert "can't change it any more" in riya.say("wait, I want it", "still_wants")
    assert riya.did == ["REATTEMPT_SCHEDULED", "RTO_CONFIRMED"]
