"""Hand over to a person: while a person has the chat, the agent sends nothing and writes nothing to the TMS."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date

import pytest

from app.conversation import hand_over, one_reminder, stages
from app.foundation.handover_shapes import Facts
from app.timeline.one_file import open_file
from tests.conversation.read_back import HOME
from tests.write_back.save_first import writes


def desk():
    with open_file() as db:
        return hand_over.waiting(db)


def test_while_a_person_has_it_the_agent_only_saves_the_message(customer, monkeypatch):
    riya = customer()
    assert hand_over.take(riya.id, "Asha")
    monkeypatch.setattr(stages.understand, "read", lambda *_: pytest.fail("the AI must not be asked"))
    assert stages.reply(riya.id, "yes, my number is 0123456789") == []
    assert writes() == [] and riya.saved("customer") == ["yes, my number is [number]"] and len(riya.saved()) == 1


def test_only_one_person_can_have_it(customer):
    riya = customer()
    with ThreadPoolExecutor(6) as pool:
        assert sorted(pool.map(lambda n: hand_over.take(riya.id, f"person {n}"), range(6))) == [False] * 5 + [True]


def test_only_the_person_who_has_it_can_write(customer):
    riya = customer()
    assert not hand_over.write(riya.id, "Asha", "hello")  # not taken yet
    hand_over.take(riya.id, "Asha")
    assert hand_over.write(riya.id, "Asha", "Hello, I am from the team. We come at 5.")
    assert not hand_over.write(riya.id, "Ravi", "me too")
    assert riya.saved()[1:] == ["Hello, I am from the team. We come at 5."]


def test_what_a_person_writes_is_covered_in_our_records_too(customer):
    riya = customer()
    hand_over.take(riya.id, "Asha")
    hand_over.write(riya.id, "Asha", "Call us on 0123456789")
    assert riya.saved()[-1] == "Call us on [number]"


def test_an_exact_stop_still_works_and_then_nobody_can_write(customer):
    riya = customer()
    hand_over.take(riya.id, "Asha")
    assert riya.say("STOP") == "" and riya.shipment["opted_out"]
    assert not hand_over.write(riya.id, "Asha", "sorry to hear that") and len(riya.saved()) == 1
    hand_over.hand_back(riya.id)
    assert len(riya.saved()) == 1


def test_after_handing_back_the_agent_asks_the_open_question_again(customer):
    """A yes must answer our question, not something the person wrote in between."""
    arjun = customer("COD_NOT_READY")
    hand_over.take(arjun.id, "Asha")
    hand_over.hand_back(arjun.id)
    assert arjun.saved()[-1] == "Would you like to pay online instead of cash?"
    assert arjun.shipment["payment_link"] is None
    assert "https" in arjun.say("yes", "yes")


@pytest.mark.parametrize("stage", ["booked", "returned", "closed"])
def test_after_the_end_handing_back_sends_nothing(customer, stage):
    riya = customer()
    with open_file() as db:
        db.execute("UPDATE cases SET stage = ?, booked_day = '2026-12-24', booked_slot = 'morning'", [stage])
    hand_over.take(riya.id, "Asha")
    hand_over.hand_back(riya.id)
    assert len(riya.saved()) == 1


def test_handing_back_a_chat_nobody_has_does_nothing(customer):
    riya = customer()
    hand_over.hand_back(riya.id)
    assert len(riya.saved()) == 1


def test_a_person_who_takes_it_while_the_ai_reads_wins(customer, monkeypatch):
    riya = customer()

    def slow(*_):
        hand_over.take(riya.id, "Asha")
        return Facts(wants=("yes",)), "test"
    monkeypatch.setattr(stages.understand, "read", slow)
    assert stages.reply(riya.id, "yes") == [] and writes() == []


def test_a_person_who_takes_it_while_the_tms_books_sees_the_result_and_we_stay_silent(customer, monkeypatch):
    riya = customer()

    def book(case_id, jobs):
        hand_over.take(riya.id, "Asha")
        return stages.right_order.do(case_id, jobs)
    monkeypatch.setattr(stages.understand, "read", lambda *_: (Facts(wants=("yes",)), "test"))
    assert stages.reply(riya.id, "yes", book) == []
    assert riya.booked == [(24, "morning")] and riya.case()["stage"] == "booked" and len(riya.saved()) == 1


def test_a_chat_that_has_not_started_waits_until_the_person_gives_it_back(tms, clock):
    from app.intake.open_case import open_case
    with open_file() as db:
        case = open_case(db, tms.failures[0]).id
    hand_over.take(case, "Asha")
    assert stages.start(case) == []
    hand_over.hand_back(case)
    assert len(stages.start(case)) == 1


def test_one_list_with_every_reason(customer, tms):
    unread, failed, twice, rude, far = (customer("ADDRESS_ISSUE" if n in (2, 4) else "CUSTOMER_NOT_REACHABLE", awb=f"DLV3{n}")
                                        for n in range(5))
    unread.say("...")  # the AI is down
    tms.down = True
    failed.say("yes", "yes")
    tms.down = False
    for _ in range(2):
        twice.say("Flat 12, Test Towers, near City Bank, 999999", "new_address")
        rude.say("idiots", "abuse")
    tms.served.add("194101")
    far.say(HOME.replace("560034", "194101"), "new_address")
    assert desk() == {unread.id: "nobody has read their last message: the AI gave no usable answer", failed.id: "no_answer",
                      twice.id: "the pincode was wrong twice", rude.id: "only insults, twice",
                      far.id: "we don't know the city of this pincode"}


def test_an_unread_message_stays_on_the_list_until_a_person_has_looked(customer):
    """It could be a STOP in other words. So a later booking doesn't hide it."""
    riya = customer()
    riya.say("...")
    riya.say("yes", "yes")
    assert "nobody has read" in desk()[riya.id]
    hand_over.take(riya.id, "Asha")
    hand_over.hand_back(riya.id)
    assert desk() == {}


def test_a_booking_takes_the_other_reasons_off_the_list(customer):
    riya = customer()
    riya.say("idiots", "abuse")
    riya.say("idiots", "abuse")
    assert desk()
    riya.say("fine, come tomorrow evening", "new_slot", slot="evening")
    riya.say("yes", "yes")
    assert desk() == {}


def test_the_timeline_shows_who_did_what(customer):
    riya = customer()
    hand_over.take(riya.id, "Asha")
    hand_over.write(riya.id, "Asha", "hello")
    hand_over.hand_back(riya.id)
    assert [what for what in riya.steps() if "Asha" in what] == ["Asha took the chat", "Asha wrote to the customer", "Asha gave the chat back"]


def circles(customer):
    return hand_over.CIRCLES == desk().get(customer.id)


def test_the_third_time_we_ask_the_same_question_the_desk_is_told(customer):
    ravi = customer()
    ravi.say("not tomorrow, on the 24th", "unclear")
    assert not circles(ravi)
    answer = ravi.say("I said the 24th!", "unclear")
    assert "I've asked a person from our team" in answer and "Shall we come tomorrow, Thursday morning" in answer  # it still answers
    assert circles(ravi)
    assert "person" not in ravi.say("hello??", "unclear")  # we say it once
    ravi.say("fine, yes", "yes")
    assert ravi.booked == [(24, "morning")] and desk() == {}  # solved, so nobody has to look


def test_a_new_answer_each_time_is_not_a_circle(customer):
    riya = customer("ADDRESS_ISSUE")
    for text in ("the address is wrong", "Flat 12, Test Towers", "near City Bank", "560034"):
        riya.say(text, "new_address")
    assert "Is this your new address" in riya.saved()[-1] and not circles(riya)
    riya = customer(awb="DLV10")
    for day in (24, 25, 26):  # three wishes, three different offers
        riya.say("another day", "new_slot", day=date(2026, 12, day), slot="evening")
    assert not circles(riya)


def test_going_back_and_forth_between_two_questions_is_a_circle_too(customer):
    riya = customer("ADDRESS_ISSUE")
    for _ in range(3):
        riya.say("Flat 12, Test Towers, 560034", "new_address")  # we ask for the landmark
        riya.say("City Bank", "new_address")                     # we show the address, and they say it is wrong
    assert "Is this your new address" in riya.saved()[-1] and circles(riya)


def test_after_a_booking_we_count_from_zero(customer):
    riya = customer()
    riya.say("hm", "unclear")
    riya.say("yes", "yes")
    riya.say("friday evening instead", "new_slot", day=date(2026, 12, 25), slot="evening")
    riya.say("hm", "unclear")
    assert desk() == {}


def test_the_reminder_does_not_count_because_they_had_not_answered(customer, clock):
    riya = customer()
    clock.later(hours=1)
    one_reminder.look()
    riya.say("what?", "unclear")
    assert not circles(riya)


def test_after_a_person_gave_it_back_we_count_from_zero(customer):
    ravi = customer()
    for _ in range(2):
        ravi.say("hm", "unclear")
    hand_over.take(ravi.id, "Asha")
    hand_over.hand_back(ravi.id)
    ravi.say("hm", "unclear")
    assert desk() == {}


def test_an_older_reason_is_not_replaced(customer):
    riya = customer("ADDRESS_ISSUE")
    for _ in range(4):
        riya.say("Flat 12, Test Towers, near City Bank, 999999", "new_address")
    assert desk() == {riya.id: hand_over.WRONG_TWICE}
