"""Look on a timer + Give up safely: what the TMS did not answer is sent again by itself, with the same ticket."""
import threading

import pytest

from app.channels import one_at_a_time
from app.conversation import hand_over
from app.intake import timer
from app.timeline.one_file import open_file
from tests.conversation.read_back import HOME
from tests.write_back.save_first import writes


@pytest.fixture
def failed(customer, tms, clock):
    """A customer said yes while the TMS was down. Now it is back, and a minute has passed."""
    asha = customer()
    tms.down = True
    asha.say("yes", "yes")
    tms.down = False
    clock.later(minutes=1)
    return asha


def test_it_is_booked_a_minute_later_and_the_customer_hears_it(failed):
    timer.try_again()
    assert failed.booked == [(24, "morning")] and "is booked for" in failed.saved()[-1]
    with open_file() as db:
        assert hand_over.waiting(db) == {}
    timer.try_again()
    assert len(failed.booked) == 1 and len(failed.saved()) == 3 and len(writes()) == 1


def test_a_booking_that_did_arrive_is_not_made_twice(customer, tms, clock):
    asha = customer()
    tms.lost = 99
    asha.say("yes", "yes")
    tms.lost = 0
    clock.later(minutes=1)
    timer.try_again()
    assert len(asha.booked) == 1 and "is booked for" in asha.saved()[-1]


def test_while_the_tms_is_down_we_say_nothing_and_wait_longer_each_time(failed, tms, clock):
    tms.down, said, tries = True, failed.saved(), []
    for minute in range(1, 90):
        before = len(failed.steps())
        timer.try_again()
        if len(failed.steps()) > before:
            tries.append(minute)
        clock.later(minutes=1)
    assert tries == [1, 2, 4, 8, 16, 32] and failed.saved() == said
    with open_file() as db:
        assert hand_over.waiting(db) == {failed.id: "no_answer"}  # the desk has had it all the time


@pytest.mark.parametrize("text, wants", [("no, friday evening", "new_slot"), ("no", "no"), ("who is this?", "what_parcel")])
def test_when_they_wrote_something_since_only_their_next_yes_counts(failed, text, wants):
    failed.say(text, wants)
    timer.try_again()
    assert failed.booked == []


def test_not_when_a_person_has_the_chat_or_had_a_look(failed, clock):
    hand_over.take(failed.id, "Ritu")
    timer.try_again()
    hand_over.hand_back(failed.id)
    clock.later(minutes=5)
    timer.try_again()
    assert failed.booked == []


def test_a_slot_that_has_passed_stays_with_the_desk(customer, tms, clock):
    clock.later(hours=5, minutes=45)  # quarter to four, and the evening starts at four
    asha = customer()
    asha.say("today evening", "new_slot", day=clock.now.date(), slot="evening")
    tms.down = True
    asha.say("yes", "yes")
    tms.down = False
    clock.later(minutes=30)
    timer.try_again()
    assert asha.booked == []


def test_a_new_address_is_also_sent_again(customer, tms, clock):
    asha = customer("ADDRESS_ISSUE")
    asha.say(HOME, "new_address")
    tms.down = True
    asha.say("yes", "yes")
    tms.down = False
    clock.later(minutes=1)
    timer.try_again()
    assert asha.did == ["ADDRESS_UPDATED"] and "Shall we come" in asha.saved()[-1]


def test_a_stop_that_the_tms_did_not_hear_is_sent_again_in_silence(customer, tms, clock):
    asha = customer()
    tms.down = True
    asha.say("STOP")
    tms.down = False
    said = asha.saved()
    clock.later(minutes=1)
    timer.try_again()
    assert asha.did == ["OPTED_OUT"] and asha.saved() == said


def test_it_waits_in_the_same_line_as_the_customers_messages(failed, monkeypatch):
    """They write while we try again: their message is read after it, so the two can't mix."""
    order, started, go_on = [], threading.Event(), threading.Event()

    def ours():
        started.set()
        go_on.wait(5)
        order.append("ours")
        return True
    monkeypatch.setattr(one_at_a_time, "work", lambda case_id, text, asked: order.append(text) or [])
    first = threading.Thread(target=one_at_a_time.in_line, args=[failed.id, ours])
    second = threading.Thread(target=one_at_a_time.reply, args=[failed.id, "hello"])
    first.start(), started.wait(5), second.start()
    second.join(0.05)
    assert one_at_a_time.in_line(failed.id, ours) is None  # someone is busy with this chat, so not now
    go_on.set()
    first.join(5), second.join(5)
    assert order == ["ours", "hello"] and one_at_a_time._last == {}
