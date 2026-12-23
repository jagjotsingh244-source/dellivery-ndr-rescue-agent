"""The desk's numbers: rescued means the customer agreed to a new slot AND the TMS has it. Nothing else counts."""
import pytest

from app.conversation import hand_over
from app.timeline import numbers
from app.timeline.one_file import open_file


def count(kind="real"):
    with open_file() as db:
        return numbers.count(db)[kind]


def test_with_no_chats_there_are_no_percentages_to_show(tms):
    assert count() == {"contacted": 0, "replied": 0, "resolved": 0, "rescued": 0, "rescued_percent": None,
                       "minutes_to_resolve": None, "rupees_per_rescue": None}


def test_ravi_said_yes_but_the_tms_never_confirmed_so_he_is_not_rescued(customer, tms):
    ravi = customer()
    tms.down = True
    ravi.say("yes", "yes")
    assert (count()["contacted"], count()["rescued"], count()["resolved"]) == (1, 0, 0)
    tms.down = False
    ravi.say("yes", "yes")
    assert (count()["rescued"], count()["rescued_percent"]) == (1, 100)


def test_a_return_and_a_stop_are_resolved_but_not_rescued(customer):
    meena, farhan, asha, riya = (customer(awb=f"DLV5{n}") for n in range(4))
    meena.say("yes", "yes")
    farhan.say("send it back", "return")
    farhan.say("yes", "yes")
    asha.say("STOP")
    assert (count()["contacted"], count()["resolved"], count()["rescued"], count()["rescued_percent"]) == (4, 3, 1, 25)


def test_a_booking_that_is_then_sent_back_is_no_longer_rescued(customer):
    farhan = customer()
    farhan.say("yes", "yes")
    assert count()["rescued"] == 1
    farhan.say("send it back", "return")
    farhan.say("yes", "yes")
    assert (count()["rescued"], count()["resolved"]) == (0, 1)


def test_a_change_the_tms_never_confirmed_is_not_rescued_because_we_dont_know_which_slot_it_has(customer, tms):
    riya = customer()
    riya.say("yes", "yes")
    riya.say("evening is better", "new_slot", slot="evening")
    tms.down = True
    riya.say("yes", "yes")
    assert count()["rescued"] == 0


def test_a_new_address_alone_is_not_rescued_because_no_driver_has_a_date(customer):
    from tests.conversation.read_back import HOME
    riya = customer("ADDRESS_ISSUE")
    riya.say(HOME, "new_address")
    riya.say("yes", "yes")
    assert riya.shipment["address"]["pincode"] == "560034" and count()["rescued"] == 0
    riya.say("yes", "yes")
    assert count()["rescued"] == 1


def test_time_to_resolve_is_the_middle_one_from_our_first_message_to_the_tms_answer(customer, clock):
    chats = [customer(awb=f"DLV5{n}") for n in range(3)]
    for chat, minutes in zip(chats, (5, 5, 300)):  # done after 5, 10 and 310 minutes
        clock.later(minutes=minutes)
        chat.say("yes", "yes")
    assert count()["minutes_to_resolve"] == 10


def test_a_later_change_does_not_make_it_slower(customer, clock):
    riya = customer()
    clock.later(minutes=5)
    riya.say("yes", "yes")
    clock.later(minutes=60)
    riya.say("evening is better", "new_slot", slot="evening")
    riya.say("yes", "yes")
    assert count()["minutes_to_resolve"] == 5


def test_a_person_taking_the_chat_changes_no_number(customer):
    riya = customer()
    riya.say("yes", "yes")
    before = count()
    hand_over.take(riya.id, "Asha")
    assert count() == before


def test_nobody_replied_explains_why_nobody_was_rescued(customer):
    customer(awb="SILENT")
    assert (count()["contacted"], count()["replied"], count()["rescued"]) == (1, 0, 0)
    riya = customer(awb="RIYA")
    riya.say("hello", "off_topic")
    riya.say("hello?", "off_topic")
    assert (count()["contacted"], count()["replied"]) == (2, 1)  # two messages, but one customer


def test_ten_rescued_test_parcels_do_not_make_the_real_number_look_better(customer, tms):
    from app.conversation import stages
    from app.intake.open_case import open_case
    customer()  # a real one, who hasn't answered
    for kind in ({"test": True}, {"judge_key": "their-key"}):
        with open_file() as db:
            case = open_case(db, tms.add(), **kind)
        stages.start(case.id)
        stages.reply(case.id, "yes")  # the pretend AI knows "yes"
    assert (count("real")["contacted"], count("real")["rescued_percent"]) == (1, 0)
    assert (count("test")["contacted"], count("test")["rescued_percent"]) == (2, 100)


def test_a_case_we_have_not_written_to_is_not_contacted(tms, clock):
    from app.intake.open_case import open_case
    with open_file() as db:
        open_case(db, tms.failures[0])
    assert count()["contacted"] == 0
