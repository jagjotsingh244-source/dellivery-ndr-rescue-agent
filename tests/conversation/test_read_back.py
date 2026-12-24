"""Read back, then write: whatever they ask for, the TMS hears nothing before a yes to the question that repeats it."""
from datetime import date

import pytest

from app.conversation import read_back, stages
from app.decide import pincode_first
from app.foundation.handover_shapes import Address, Booking, Prepaid, Return, Stop
from app.timeline.one_file import open_file
from app.write_back import right_order
from tests.conversation.read_back import HOME, HOME_READ_BACK
from tests.write_back.save_first import writes

FRIDAY = date(2026, 12, 25)
# Every kind of write -> what they say, what the AI reads, the words that repeat it, and what the TMS does after the yes.
EVERY_KIND = {
    Booking: (("come friday evening", "new_slot"), dict(day=FRIDAY, slot="evening"), "Shall we come Friday evening?", "REATTEMPT_SCHEDULED"),
    Prepaid: (("I'll pay online", "prepaid"), {}, "pay online instead of cash?", "PAYMENT_LINK_SENT"),
    Return: (("send it back", "return"), {}, "Shall we send the parcel back", "RTO_CONFIRMED"),
    Address: ((HOME, "new_address"), {}, HOME_READ_BACK, "ADDRESS_UPDATED")}


def test_no_kind_of_write_is_missing_here():
    assert set(EVERY_KIND) | {Stop} == set(right_order.ORDER)  # a STOP is done at once, and never asked back


@pytest.mark.parametrize("kind", EVERY_KIND)
def test_nothing_is_written_before_the_yes(customer, kind):
    said, time, repeats, done = EVERY_KIND[kind]
    riya = customer()
    assert repeats in riya.say(*said, **time)
    assert riya.did == [] and writes() == []
    riya.say("hmm", "unclear")
    assert riya.did == [] and writes() == []
    riya.say("yes", "yes")
    assert riya.did == [done]


@pytest.mark.parametrize("kind", EVERY_KIND)
def test_a_no_writes_nothing(customer, kind):
    said, time, _, _ = EVERY_KIND[kind]
    riya = customer()
    riya.say(*said, **time)
    riya.say("no", "no")
    assert writes() == []


@pytest.mark.parametrize("kind", EVERY_KIND)
def test_what_is_sent_is_exactly_what_was_asked(customer, kind):
    said, time, _, _ = EVERY_KIND[kind]
    riya = customer()
    riya.say(*said, **time)
    with open_file() as db:
        assert isinstance(read_back.job_for(read_back.find(db, riya.id)), kind)


def test_the_address_and_the_wished_slot(customer):
    riya = customer("ADDRESS_ISSUE")
    answer = riya.say(HOME + ". come friday evening", "new_address", "new_slot", day=FRIDAY, slot="evening")
    assert answer == f"Thank you. Is this your new address: {HOME_READ_BACK}? Reply yes to confirm."
    assert riya.say("yes", "yes") == ("Thank you, your new address is saved. "
                                      "Shall we come Friday evening? Reply yes to confirm, or tell us a better time.")
    riya.say("yes", "yes")
    assert riya.did == ["ADDRESS_UPDATED", "REATTEMPT_SCHEDULED"] and riya.booked == [(25, "evening")]
    assert riya.shipment["address"] == {"line1": "Flat 12, Test Towers, Model Road", "landmark": "City Bank",
                                        "city": "Bengaluru", "pincode": "560034"}


def test_a_correction_is_read_back_again(customer):
    riya = customer("ADDRESS_ISSUE")
    riya.say(HOME, "new_address")
    assert "Old Mill" in riya.say("yes, but the landmark is Old Mill", "yes", "new_address") and riya.did == []
    assert "right house number" in riya.say("no", "no")
    assert "Flat 14" in riya.say("Flat 14, Test Towers", "new_address")
    riya.say("yes", "yes")
    assert (riya.shipment["address"]["line1"], riya.shipment["address"]["landmark"]) == ("Flat 14, Test Towers", "Old Mill")


def test_our_records_hold_no_word_of_it_but_the_customer_sees_it_all(customer):
    riya = customer("ADDRESS_ISSUE")
    shown = riya.say(HOME, "new_address")
    assert HOME_READ_BACK in shown
    assert riya.saved()[-1] == "Thank you. Is this your new address: [address]? Reply yes to confirm."
    assert read_back.for_customer(riya.id, riya.saved()[-1]) == shown  # so their own page can show it after a refresh


def test_after_a_restart_we_ask_for_it_again(customer):
    riya = customer("ADDRESS_ISSUE")
    riya.say(HOME, "new_address")
    pincode_first._drafts.clear()
    answer = riya.say("yes", "yes")
    assert answer == "Sorry, we need your new address once more. Please send your house number and street."
    assert riya.did == [] and riya.case()["question"] == "house"


def test_when_the_tms_is_down_the_same_yes_works_later(customer, tms):
    riya = customer("ADDRESS_ISSUE")
    riya.say(HOME, "new_address")
    tms.down = True
    answer = riya.say("yes", "yes")
    assert "couldn't do that" in answer and "saved" not in answer and "Shall we come" not in answer
    assert writes()[-1]["state"] == "gave_up" and writes()[-1]["body"] is None  # wiped, although it never arrived
    tms.down = False
    assert "address is saved" in riya.say("yes", "yes") and riya.did == ["ADDRESS_UPDATED"]


def test_when_the_tms_refuses_the_pincode_after_all_we_ask_for_another(customer, tms):
    riya = customer("ADDRESS_ISSUE")
    riya.say(HOME, "new_address")
    tms.served.clear()
    assert "can't deliver to that pincode" in riya.say("yes", "yes") and riya.case()["question"] == "pincode"


def test_paying_online_is_not_forgotten_while_we_fix_the_address(customer):
    riya = customer("ADDRESS_ISSUE")
    riya.say(HOME + ". I will pay online", "new_address", "prepaid")
    assert "pay online instead of cash?" in riya.say("yes", "yes")
    assert "Shall we come" in riya.say("yes", "yes") and riya.did == ["ADDRESS_UPDATED", "PAYMENT_LINK_SENT"]


def test_after_a_restart_in_the_middle_the_customer_hears_that_it_is_saved(customer, monkeypatch):
    from app.write_back import save_first

    class PowerCut(BaseException):
        pass

    def cut(*args, **kwargs):
        raise PowerCut
    riya = customer("ADDRESS_ISSUE")
    riya.say(HOME, "new_address")
    with monkeypatch.context() as m, pytest.raises(PowerCut):
        m.setattr(save_first, "call", cut)
        riya.say("yes", "yes")
    pincode_first._drafts.clear()
    stages.after_restart(save_first.unfinished())
    assert riya.did == ["ADDRESS_UPDATED"] and "address is saved. Shall we come" in riya.saved()[-1]
