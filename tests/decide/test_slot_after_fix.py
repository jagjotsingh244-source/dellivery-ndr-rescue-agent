"""A fix still needs a slot: after the switch to prepaid, the link and the slot question go out together."""
import pytest

from app.conversation import stages
from app.decide.slot_after_fix import already_prepaid, step
from app.foundation.handover_shapes import Facts, Step
from app.intake.open_case import open_case
from app.timeline.one_file import open_file


def test_a_yes_to_pay_online_or_asking_for_it_switches():
    assert step("pay_online", {"yes"}, False) == step("pay_online", {"prepaid"}, False) == Step(do="prepaid")


def test_out_of_the_blue_we_ask_first():
    assert step("slot", {"prepaid"}, False) == step(None, {"prepaid"}, False) == Step(ask="pay_online")


def test_it_is_never_switched_twice():
    assert step("pay_online", {"yes"}, True) == step("slot", {"prepaid"}, True) == Step(ask="slot", lead="already_prepaid")


def test_when_nothing_is_wrong_with_the_address_comes_the_slot():
    assert step("address", {"new_slot"}, False).ask == step("address", {"no"}, False).ask == "slot"
    assert step("address", {"unclear"}, False) is None and step("slot", {"yes"}, False) is None


@pytest.fixture
def arjun(tms, monkeypatch):
    """Arjun had no cash. arjun(text, wants) goes through our real Write-back to the fake TMS."""
    failed = tms.add("DLV2", "COD_NOT_READY")
    with open_file() as db:
        case = open_case(db, failed).id
    assert "pay online" in stages.start(case)[0]

    def say(text, *wants, **time):
        monkeypatch.setattr(stages.understand, "read", lambda *_: (Facts(wants=wants, **time), "test"))
        return stages.reply(case, text)[0]
    say.case, say.shipment = case, tms.shipments["DLV2"]
    return say


def test_the_link_and_the_slot_question_come_in_one_message(arjun, tms):
    answer = arjun("yes", "yes")
    assert arjun.shipment["payment_link"] in answer and "Shall we come" in answer
    assert "paid" not in answer.replace("prepaid", "") and tms.bookings == []  # a link is not a payment
    assert "is booked for" in arjun("yes", "yes") and len(tms.bookings) == 1


def test_asking_again_sends_no_second_switch(arjun):
    arjun("yes", "yes")
    assert "already sent" in arjun("I want to pay online", "prepaid")
    assert [step["event"] for step in arjun.shipment["timeline"]] == ["PAYMENT_LINK_SENT"]
    with open_file() as db:
        assert already_prepaid(db, arjun.case)


def test_if_the_switch_fails_we_say_so_and_still_ask_for_a_slot(arjun, tms):
    tms.down = True
    answer = arjun("yes", "yes")
    assert "couldn't do that" in answer and "https" not in answer and "Shall we come" in answer
