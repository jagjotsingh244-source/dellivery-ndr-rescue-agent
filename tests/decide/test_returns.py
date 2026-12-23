"""Returns: ask once, then mark it as a return. After that, nothing about the parcel can be changed."""
from datetime import date

import pytest

from app.conversation import stages
from app.decide.returns import step
from app.foundation.handover_shapes import Booking, Facts, Result, Return, Step, Stop
from app.timeline import mask_saved
from app.timeline.one_file import open_file


@pytest.mark.parametrize("want", ["return", "never_ordered"])
@pytest.mark.parametrize("question", ["slot", "want_it", "address", "pay_online", None])
def test_it_always_asks_first(question, want):
    assert step(question, {want}) == Step(ask="return")


def test_a_no_to_do_you_still_want_it_also_only_asks():
    assert step("want_it", {"no"}) == Step(ask="return")


@pytest.mark.parametrize("wants", [{"yes"}, {"return"}, {"yes", "never_ordered"}])
def test_only_an_answer_to_that_question_does_it(wants):
    assert step("return", wants) == Step(do="return")


@pytest.mark.parametrize("wants", [{"no"}, {"still_wants"}, {"yes", "new_slot"}, {"never_ordered", "still_wants"}, {"unclear"}, {"abuse"}])
def test_my_brother_ordered_it_is_not_a_return(wants):
    assert step("return", wants) is None


def test_anything_else_is_not_our_business():
    assert step("slot", {"no"}) is None and step("slot", {"yes"}) is None


@pytest.fixture
def meena(tmp_path, monkeypatch):
    """Meena's chat. meena(text, wants) returns our answer, and meena.jobs is what went to the TMS."""
    monkeypatch.setenv("RECORDS_FILE", str(tmp_path / "records.db"))
    with open_file() as db:
        db.execute("INSERT INTO cases (id, awb, brand, reason, language, stage, opened_at) "
                   "VALUES ('c1', 'DLV1', 'Plum', 'CUSTOMER_REFUSED', 'en', 'new', 'now')")
    mask_saved.remember("c1", {})
    stages.start("c1")

    def say(text, *wants, **time):
        monkeypatch.setattr(stages.understand, "read", lambda *_: (Facts(wants=wants, **time), "test"))
        return " ".join(stages.reply("c1", text, lambda _, jobs: say.jobs.extend(jobs) or say.result))
    say.jobs, say.result = [], Result(done=True)
    return say


def test_meena_never_ordered_it_and_is_sure(meena):
    assert "send the parcel back" in meena("I never ordered this", "never_ordered") and meena.jobs == []
    assert "sending the parcel back" in meena("yes", "yes") and meena.jobs == [Return(awb="DLV1")]


def test_oh_my_brother_ordered_it(meena):
    meena("I never ordered this", "never_ordered")
    assert "Shall we come" in meena("oh, my brother did", "still_wants")
    assert "is booked for" in meena("yes", "yes") and [type(job) for job in meena.jobs] == [Booking]


@pytest.mark.parametrize("wants, time", [(("new_slot",), {"day": date(2099, 1, 1), "slot": "evening"}), (("yes",), {}),
                                         (("prepaid",), {}), (("new_address",), {}), (("return",), {})])
def test_after_the_return_nothing_can_be_changed(meena, wants, time):
    """The TMS would accept a booking now, so our own code has to say no."""
    meena("I don't want it", "return")
    meena("yes", "yes")
    answer = meena("...", *wants, **time)
    assert "can't change it any more" in answer and "order it again" in answer and len(meena.jobs) == 1


def test_a_stop_still_works_after_the_return_but_books_nothing(meena):
    meena("I don't want it", "return")
    meena("yes", "yes")
    assert meena("come tomorrow, then stop messaging me", "new_slot", "stop", day=date(2099, 1, 1), slot="evening") == ""
    assert meena.jobs[1:] == [Stop(awb="DLV1")]


def test_when_the_tms_does_not_answer_we_do_not_say_it_is_done(meena):
    meena.result = Result(done=False, reason="no_answer")
    meena("I don't want it", "return")
    assert "couldn't do that" in meena("yes", "yes")
    meena.result = Result(done=True)
    assert "sending the parcel back" in meena("yes", "yes")  # the same question is still open


def test_a_new_chat_about_a_parcel_that_is_going_back_books_nothing(customer):
    first, open_too = customer(), customer()  # two chats about the same shipment
    first.say("I don't want it", "return")
    first.say("yes", "yes")
    later = customer()
    assert "already going back to the seller" in later.first and "Shall we come" not in later.first
    for chat in (open_too, later):
        assert "can't change it any more" in chat.say("yes", "yes")
    assert later.say("come tomorrow, then stop messaging me", "new_slot", "stop", day=date(2026, 12, 24), slot="evening") == ""
    assert first.did == ["RTO_CONFIRMED", "OPTED_OUT"] and first.booked == []


def test_a_return_with_one_key_says_nothing_about_another_judges_tms(customer):
    from app.tms_client.right_key import save_judge_key
    ours, judges = customer(), customer()
    with open_file() as db:
        save_judge_key(db, judges.id, "judge-key")
    ours.say("I don't want it", "return")
    ours.say("yes", "yes")
    assert "is booked for" in judges.say("yes", "yes")


def test_a_return_that_failed_does_not_count(customer, tms):
    riya = customer()
    riya.say("I don't want it", "return")
    tms.down = True
    riya.say("yes", "yes")
    tms.down = False
    assert "Shall we come" in riya.say("oh, my brother ordered it", "still_wants")
