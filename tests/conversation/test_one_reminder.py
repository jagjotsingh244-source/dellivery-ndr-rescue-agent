"""One reminder: after an hour of silence one more message, then a person looks. Never at night, never after the end."""
from concurrent.futures import ThreadPoolExecutor

import pytest

from app.conversation import hand_over, one_reminder, stages
from app.decide import pincode_first
from app.timeline.one_file import open_file
from tests.conversation.read_back import HOME


def desk():
    with open_file() as db:
        return hand_over.waiting(db)


def test_after_an_hour_the_question_is_asked_once_more(customer, clock):
    riya = customer()
    clock.later(minutes=59)
    one_reminder.look()
    assert len(riya.saved()) == 1
    clock.later(minutes=1)
    one_reminder.look()
    assert riya.saved()[1] == ("Hi again! We're still waiting for your answer about your Plum order. "
                               "Shall we come tomorrow, Thursday morning? Reply yes to confirm, or tell us a better time. Send STOP to stop these messages.")
    assert "is booked for tomorrow, Thursday morning" in riya.say("yes", "yes")


def test_then_never_again_and_a_person_looks(customer, clock):
    riya = customer()
    for _ in range(30):
        clock.later(hours=1)
        one_reminder.look()
    assert len(riya.saved()) == 2 and desk() == {riya.id: "no reply after the reminder"}


def test_the_desk_gets_it_one_hour_after_the_reminder(customer, clock):
    customer()
    clock.later(hours=1)
    one_reminder.look()
    clock.later(minutes=59)
    one_reminder.look()
    assert desk() == {}
    clock.later(minutes=1)
    one_reminder.look()
    assert len(desk()) == 1


def test_an_answer_takes_the_chat_off_the_desks_list(customer, clock):
    riya = customer()
    for _ in range(2):
        clock.later(hours=1)
        one_reminder.look()
    riya.say("sorry, I was asleep", "unclear")
    assert desk() == {}
    clock.later(hours=3)
    one_reminder.look()
    assert len(riya.saved()) == 3 and desk()  # silent again: no second reminder, but a person looks


@pytest.mark.parametrize("hour, sent", [(8, 1), (9, 2), (20, 2), (21, 1), (2, 1)])
def test_only_between_9_in_the_morning_and_9_at_night(customer, clock, hour, sent):
    riya = customer()
    clock.later(days=1)
    clock.now = clock.now.replace(hour=hour)
    one_reminder.look()
    assert len(riya.saved()) == sent


def test_it_offers_a_new_time_when_the_first_one_has_passed(customer, clock):
    riya = customer()
    clock.later(days=1)
    one_reminder.look()
    assert "Shall we come tomorrow, Friday morning?" in riya.saved()[1]
    riya.say("yes", "yes")
    assert riya.booked == [(25, "morning")]


@pytest.mark.parametrize("ending", ["a stop", "a booking", "a return", "a polite closing", "a person has it", "a change after the booking"])
def test_never_after_the_end(customer, clock, ending):
    riya = customer()
    if ending == "a stop":
        riya.say("STOP")
    elif ending == "a booking":
        riya.say("yes", "yes")
    elif ending == "a return":
        riya.say("send it back", "return")
        riya.say("yes", "yes")
    elif ending == "a polite closing":
        riya.say("idiots", "abuse")
        riya.say("idiots!!", "abuse")
    elif ending == "a person has it":
        hand_over.take(riya.id, "Asha")
    else:
        riya.say("yes", "yes")
        riya.say("evening instead", "new_slot", slot="evening")
    said = riya.saved()
    for _ in range(3):
        clock.later(hours=1)
        one_reminder.look()
    assert riya.saved() == said and "no reply after the reminder" not in desk().values()


def test_two_runs_at_once_send_one(customer, clock):
    chats = [customer(awb=f"DLV{n}") for n in range(20, 25)]
    clock.later(hours=1)
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(lambda _: one_reminder.look(), range(8)))
    assert [len(chat.saved()) for chat in chats] == [2] * 5


def test_one_broken_chat_does_not_stop_the_others(customer, clock, monkeypatch, caplog):
    broken, fine = customer(awb="DLV21"), customer(awb="DLV22")
    real = one_reminder.ask
    monkeypatch.setattr(one_reminder, "ask", lambda db, case, *more: 1 / 0 if case["id"] == broken.id else real(db, case, *more))
    clock.later(hours=1)
    one_reminder.look()
    assert (len(broken.saved()), len(fine.saved())) == (1, 2) and "ZeroDivisionError" in caplog.text


def test_it_repeats_the_question_that_is_open_in_their_language(customer, clock):
    arjun = customer("COD_NOT_READY", language="hi")
    clock.later(hours=1)
    one_reminder.look()
    assert "ऑनलाइन भुगतान करना चाहेंगे" in arjun.saved()[1] and "रोको" in arjun.saved()[1]
    assert arjun.case()["question"] == "pay_online"


def test_the_address_is_covered_in_a_reminder_too_and_asked_again_after_a_restart(customer, clock):
    riya, meena = customer("ADDRESS_ISSUE"), customer("ADDRESS_ISSUE", awb="DLV8")
    riya.say(HOME, "new_address")
    meena.say(HOME, "new_address")
    pincode_first._drafts.pop(meena.id)  # as after a restart
    clock.later(hours=1)
    one_reminder.look()
    assert "Is this your new address: [address]?" in riya.saved()[-1]
    assert "house number" in meena.saved()[-1]


def test_an_angry_customer_who_wrote_nothing_else_is_still_counted(customer, clock):
    riya = customer()
    riya.say("idiots", "abuse")
    clock.later(hours=1)
    one_reminder.look()
    assert "won't ask any more" in riya.say("idiots!!", "abuse")


def test_the_timer_runs_it_even_when_the_tms_is_down(customer, clock, tms, monkeypatch):
    from app.intake import timer

    class Enough(BaseException):
        pass

    pauses = []

    def stop(seconds):
        pauses.append(seconds)
        if len(pauses) == 2:  # the first is the minute after a start
            raise Enough
    riya = customer()
    clock.later(hours=1)
    tms.down = True
    monkeypatch.setattr(timer, "time", type("Time", (), {"sleep": staticmethod(stop)}))
    with pytest.raises(Enough):
        timer.keep_looking()
    assert len(riya.saved()) == 2


def test_a_reminder_does_not_restart_a_chat_that_never_started(tms, clock):
    from app.intake.open_case import open_case
    with open_file() as db:
        case = open_case(db, tms.failures[0]).id
    clock.later(hours=5)
    one_reminder.look()
    assert "Hi again" not in stages.start(case)[0]
