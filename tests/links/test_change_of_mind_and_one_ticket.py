"""Change of mind + One ticket: with the old ticket the TMS keeps the old slot, so a new wish gets a new ticket."""
from datetime import date

from tests.write_back.save_first import writes


def test_a_new_wish_gets_a_new_ticket_and_the_tms_really_moves_the_slot(customer):
    riya = customer()
    riya.say("yes", "yes")
    riya.say("friday evening instead", "new_slot", day=date(2026, 12, 25), slot="evening")
    riya.say("yes", "yes")
    tickets = [write["ticket"] for write in writes()]
    assert len(tickets) == len(set(tickets)) == 2
    assert riya.shipment["next_attempt"] == {"date": "2026-12-25", "slot": "evening"}


def test_the_same_wish_again_makes_no_ticket(customer):
    riya = customer()
    for _ in range(3):
        riya.say("yes", "yes")
    riya.say("tomorrow morning please", "new_slot", day=date(2026, 12, 24), slot="morning")
    assert len(writes()) == 1
