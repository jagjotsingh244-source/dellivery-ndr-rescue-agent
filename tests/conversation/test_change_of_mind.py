"""Change of mind: a new wish after the booking is a new decision, and the old booking stays until they say yes."""
from datetime import date

import pytest

from tests.conversation.read_back import HOME, HOME_READ_BACK
from tests.write_back.save_first import writes

THURSDAY, FRIDAY, SATURDAY = (date(2026, 12, day) for day in (24, 25, 26))


@pytest.fixture
def riya(customer):
    """Riya has a booking for tomorrow morning."""
    riya = customer()
    assert "is booked for tomorrow, Thursday morning" in riya.say("yes", "yes")
    return riya


def test_a_new_time_is_asked_first_and_then_booked_with_a_new_ticket(riya):
    assert "Shall we come Friday evening?" in riya.say("come friday evening instead", "new_slot", day=FRIDAY, slot="evening")
    assert riya.booked == [(24, "morning")]
    assert "is booked for Friday evening" in riya.say("yes", "yes")
    assert riya.booked == [(24, "morning"), (25, "evening")] and riya.shipment["next_attempt"]["slot"] == "evening"
    assert len({write["ticket"] for write in writes()}) == 2


@pytest.mark.parametrize("wants", [("no",), ("still_wants",), ("abuse",)])
def test_without_a_yes_the_old_booking_stays(riya, wants):
    riya.say("come friday evening instead", "new_slot", day=FRIDAY, slot="evening")
    assert riya.say("no, leave it", *wants).endswith("already booked for tomorrow, Thursday morning.")
    assert riya.booked == [(24, "morning")] and riya.case()["stage"] == "booked"
    assert "already booked for tomorrow, Thursday morning" in riya.say("yes", "yes")  # and the offer is gone
    assert len(riya.booked) == 1


def test_the_same_time_again_is_already_booked(riya):
    assert riya.say("come tomorrow morning", "new_slot", day=THURSDAY, slot="morning") == \
        "Your delivery is already booked for tomorrow, Thursday morning."
    assert len(writes()) == 1


def test_only_the_half_they_name_changes(riya):
    assert "Shall we come tomorrow, Thursday evening?" in riya.say("evening instead", "new_slot", slot="evening")
    assert "Shall we come Friday evening?" in riya.say("no, friday", "no", "new_slot", day=FRIDAY)


def test_another_time_without_saying_which_is_never_the_booked_one(riya):
    assert "Shall we come Saturday morning?" in riya.say("I need another day", "new_slot")
    riya.say("yes", "yes")
    assert "Shall we come Friday morning?" in riya.say("I need another day again", "new_slot")


def test_a_day_we_cannot_do_gives_the_reason_and_the_booking_stays(customer, clock):
    riya = customer()
    clock.later(days=3)  # Saturday, so Monday is the day after Sunday
    riya.say("monday morning", "new_slot", day=date(2026, 12, 28), slot="morning")
    riya.say("yes", "yes")
    answer = riya.say("come on sunday morning", "new_slot", day=date(2026, 12, 27), slot="morning")
    assert "don't deliver on Sundays" in answer and len(riya.booked) == 1


def test_a_change_back_to_the_first_time_is_booked_again(riya):
    for day, slot in ((FRIDAY, "evening"), (THURSDAY, "morning")):
        riya.say("...", "new_slot", day=day, slot=slot)
        riya.say("yes", "yes")
    assert riya.booked == [(24, "morning"), (25, "evening"), (24, "morning")]


def test_if_the_change_fails_we_do_not_claim_the_old_time_is_still_there(riya, tms):
    """The answer got lost, so the TMS may have the new time or the old one."""
    riya.say("friday evening", "new_slot", day=FRIDAY, slot="evening")
    tms.down = True
    assert "couldn't confirm" in riya.say("yes", "yes")
    tms.down = False
    assert "Shall we come tomorrow, Thursday morning?" in riya.say("then keep tomorrow morning", "new_slot", day=THURSDAY, slot="morning")
    riya.say("yes", "yes")
    assert riya.booked[-1] == (24, "morning")


def test_a_new_address_after_the_booking(riya):
    assert HOME_READ_BACK in riya.say(HOME, "new_address")
    assert riya.say("yes", "yes") == ("Thank you, your new address is saved. "
                                      "Your delivery is already booked for tomorrow, Thursday morning.")
    assert riya.did == ["REATTEMPT_SCHEDULED", "ADDRESS_UPDATED"]


def test_a_new_address_and_a_new_time_after_the_booking(riya):
    riya.say(HOME + ", come friday evening", "new_address", "new_slot", day=FRIDAY, slot="evening")
    assert "Shall we come Friday evening?" in riya.say("yes", "yes")


def test_paying_online_after_the_booking(riya):
    assert "pay online instead of cash?" in riya.say("I'll pay online", "prepaid") and len(riya.did) == 1
    answer = riya.say("yes", "yes")
    assert riya.shipment["payment_link"] in answer and answer.endswith("already booked for tomorrow, Thursday morning.")


def test_a_return_after_the_booking_needs_its_own_yes(riya):
    assert "Shall we send the parcel back" in riya.say("I don't want it any more", "return") and len(riya.did) == 1
    assert "already booked for tomorrow, Thursday morning" in riya.say("no, keep it", "no")
    riya.say("I don't want it", "return")
    assert "sending the parcel back" in riya.say("yes", "yes") and riya.shipment["status"] == "RTO_CONFIRMED"
    assert "can't change it any more" in riya.say("come friday", "new_slot", day=FRIDAY) and len(riya.booked) == 1


@pytest.mark.parametrize("wants", [("unclear",), ("off_topic",), ("abuse",), ("still_wants",), ("no",)])
def test_anything_else_after_the_booking_only_repeats_it(riya, wants):
    assert "already booked for tomorrow, Thursday morning" in riya.say("...", *wants)
    assert len(riya.booked) == 1 and riya.case()["stage"] == "booked"
