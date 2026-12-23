"""Read back + One ticket: the TMS has no undo, so there is no ticket at all before the yes, and only one after it."""
from tests.conversation.read_back import HOME
from tests.write_back.save_first import writes


def test_a_ticket_is_made_only_after_the_yes(customer):
    riya = customer("ADDRESS_ISSUE")
    riya.say(HOME, "new_address")
    riya.say("no, wait", "no")
    riya.say("Flat 14, Test Towers", "new_address")
    assert writes() == []
    riya.say("yes", "yes")
    assert [write["action"] for write in writes()] == ["address"]
    assert riya.shipment["address"]["line1"] == "Flat 14, Test Towers"


def test_a_yes_after_a_failure_does_not_save_the_address_twice(customer, tms):
    riya = customer("ADDRESS_ISSUE")
    riya.say(HOME, "new_address")
    tms.lost = 99  # it does the work, but we never hear about it
    riya.say("yes", "yes")
    tms.lost = 0
    riya.say("yes", "yes")
    assert set(riya.did) == {"ADDRESS_UPDATED"} and riya.shipment["address"]["pincode"] == "560034"
