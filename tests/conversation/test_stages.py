"""Chat stages: always knows which question it is on, even after a restart."""
from datetime import date, datetime

import pytest

from app.conversation import stages
from app.foundation import india_clock
from app.foundation.handover_shapes import Booking, Facts, Prepaid, Result
from app.foundation.india_clock import INDIA
from app.timeline import mask_saved
from app.timeline.event_log import steps
from app.timeline.one_file import open_file

TOMORROW = Booking(awb="DLV1", day=date(2026, 12, 23), slot="morning")


@pytest.fixture
def chat(tmp_path, monkeypatch):
    """A chat whose first message has just gone out, on Tuesday at 8 PM. Every call opens the file afresh."""
    monkeypatch.setenv("RECORDS_FILE", str(tmp_path / "records.db"))
    at(monkeypatch, 22, 20)
    with open_file() as db:
        db.execute("INSERT INTO cases (id, awb, brand, reason, language, stage, opened_at) "
                   "VALUES ('c1', 'DLV1', 'Plum', 'CUSTOMER_NOT_REACHABLE', 'en', 'new', 'now')")
    mask_saved.remember("c1", {})
    first = stages.start("c1")
    booked = []

    def do(case_id, jobs):
        booked.extend((case_id, job) for job in jobs)
        return Result(done=True, link="https://pay/1" if isinstance(jobs[0], Prepaid) else None)
    return first, booked, lambda text: stages.reply("c1", text, do)


@pytest.fixture
def chat_about(chat, monkeypatch):
    """The same chat for another failure reason. say(text, wants) also tells what the AI read in it."""
    def start(reason):
        with open_file() as db:
            db.execute("DELETE FROM messages")
            db.execute("UPDATE cases SET stage = 'new', reason = ?, question = NULL, offer_day = NULL, offer_slot = NULL", [reason])

        def say(text, *wants):
            monkeypatch.setattr(stages.understand, "read", lambda *_: (Facts(wants=wants), "read by the AI"))
            return chat[2](text)[0]
        return stages.start("c1")[0], chat[1], say
    return start


def at(monkeypatch, day, hour):
    monkeypatch.setattr(india_clock, "now", lambda: datetime(2026, 12, day, hour, tzinfo=INDIA))


def test_the_first_message_offers_an_answer(chat):
    first, booked, _ = chat
    assert "Plum" in first[0] and "tomorrow, Wednesday morning" in first[0]
    assert booked == []  # nothing is booked before the customer says yes


def test_yes_books_exactly_what_was_offered(chat):
    _, booked, say = chat
    assert "booked" in say("Yes!")[0]
    assert booked == [("c1", TOMORROW)]


def test_an_answer_it_cannot_read_repeats_the_question(chat):
    _, booked, say = chat
    assert "tomorrow, Wednesday morning" in say("hmm")[0]
    assert booked == []


@pytest.mark.parametrize("wants", [("yes", "new_slot"), ("yes", "discount"), ("no",), ("still_wants",)])
def test_a_yes_with_something_else_in_it_does_not_book_our_slot(chat, monkeypatch, wants):
    _, booked, say = chat
    monkeypatch.setattr(stages.understand, "read", lambda *_: (Facts(wants=wants), "read by the AI"))
    say("yes, but come on Friday")
    assert booked == []


def test_a_yes_with_another_day_in_it_is_not_a_yes_to_our_slot(chat, monkeypatch):
    _, booked, say = chat
    monkeypatch.setattr(stages.understand, "read", lambda *_: (Facts(wants=("yes",), day=date(2026, 12, 25)), "read by the AI"))
    say("yes, friday")
    assert booked == []


def test_when_the_ai_is_down_we_write_nothing_and_a_person_has_to_read_it(chat, monkeypatch):
    """The message could be a STOP in other words, so even "please wait" could be wrong."""
    _, booked, say = chat
    monkeypatch.setattr(stages.understand, "read", lambda *_: (None, "the AI gave no usable answer"))
    assert say("yes") == [] and booked == []
    with open_file() as db:
        assert steps(db, "DLV1")[-1]["what"] == "a person has to read this message"


def test_a_stop_while_the_ai_is_still_reading_wins(chat, monkeypatch):
    _, booked, say = chat

    def slow(*_):
        say("STOP")
        return Facts(wants=("yes",)), "read by the AI"
    monkeypatch.setattr(stages.understand, "read", slow)
    assert say("yes please") == [] and not any(isinstance(job, Booking) for _, job in booked)


def test_a_second_yes_does_not_book_again(chat):
    _, booked, say = chat
    say("yes")
    assert "already booked" in say("yes")[0]
    assert len(booked) == 1


def test_a_late_yes_never_books_a_slot_that_has_passed(chat, monkeypatch):
    _, booked, say = chat
    at(monkeypatch, 23, 11)  # the next day, after the offered morning has started
    assert "tomorrow, Thursday morning" in say("yes")[0]
    assert booked == []
    say("yes")
    assert booked[0][1].day == date(2026, 12, 24)


def test_a_failed_booking_is_never_called_booked(chat):
    def gave_up(case_id, jobs):
        return Result(done=False, reason="no_answer")
    answer = stages.reply("c1", "yes", gave_up)[0]
    assert "couldn't confirm" in answer and "booked" not in answer
    _, booked, say = chat
    say("yes")  # still on the same question, so yes still works
    assert booked == [("c1", TOMORROW)]


def test_every_message_and_step_is_saved(chat):
    _, _, say = chat
    say("yes")
    with open_file() as db:
        assert [m["who"] for m in db.execute("SELECT who FROM messages ORDER BY id")] == ["agent", "customer", "agent"]
        assert [s["box"] for s in steps(db, "DLV1")] == ["conversation", "understand", "decide", "conversation"]


def test_an_unknown_chat_is_refused(chat):
    with pytest.raises(LookupError):
        stages.reply("nobody", "yes", None)


@pytest.mark.parametrize("reason", ["COD_NOT_READY", "CUSTOMER_REFUSED"])
def test_a_yes_to_another_question_never_books_a_slot(chat_about, reason):
    """"Would you like to pay online?" "Yes." That is not a yes to tomorrow morning."""
    first, booked, say = chat_about(reason)
    assert "Shall we come" not in first
    answer = say("yes", "yes")
    fixed = [("c1", Prepaid(awb="DLV1"))] if reason == "COD_NOT_READY" else []
    assert booked == fixed and answer.endswith("Shall we come tomorrow, Wednesday morning? Reply yes to confirm, or tell us a better time.")
    assert "is booked for" in say("yes", "yes") and booked == [*fixed, ("c1", TOMORROW)]


@pytest.mark.parametrize("reason, wants", [("ADDRESS_ISSUE", "no"), ("ADDRESS_ISSUE", "new_slot"), ("COD_NOT_READY", "no"),
                                           ("COD_NOT_READY", "prepaid"), ("CUSTOMER_REFUSED", "still_wants"),
                                           ("CUSTOMER_REFUSED", "new_slot")])
def test_other_answers_that_settle_the_question_also_go_on_to_the_slot(chat_about, reason, wants):
    _, booked, say = chat_about(reason)
    assert "Shall we come" in say("...", wants) and not any(isinstance(job, Booking) for _, job in booked)


@pytest.mark.parametrize("wants", ["yes", "new_address"])
def test_an_address_that_is_wrong_is_fixed_before_we_talk_about_a_slot(chat_about, wants):
    _, booked, say = chat_about("ADDRESS_ISSUE")
    assert say("yes, it is wrong", wants) == "Please send your house number and street." and booked == []


def test_an_unclear_answer_repeats_the_question_that_is_open(chat_about):
    _, _, say = chat_about("COD_NOT_READY")
    assert say("hmm", "unclear") == "Sorry, I didn't get that. Would you like to pay online instead of cash?"


def test_a_yes_and_a_stop_books_nothing_when_we_had_not_asked_about_a_slot(chat_about, monkeypatch):
    _, booked, _ = chat_about("COD_NOT_READY")
    monkeypatch.setattr(stages.understand, "read", lambda *_: (Facts(wants=("yes", "stop")), "read by the AI"))
    assert stages.reply("c1", "yes, and no more messages", lambda _, jobs: booked.extend(jobs) or Result(done=True)) == []
    assert [type(job).__name__ for job in booked] == ["Stop"]


@pytest.mark.parametrize("text, stopped", [
    ("deliver saturday evening to 42 sector 12 near metro station pincode 110012 stop asking to change it", False),
    ("deliver saturday evening to 42 sector 12, stop asking me and no more texting", True)])
def test_tired_of_our_question_is_not_silenced_but_a_real_stop_is(chat, monkeypatch, text, stopped):
    """An address covers the words next to it, so the AI sees only "stop". Our code looks at what they really wrote."""
    monkeypatch.setattr(stages.understand, "read", lambda *_: (Facts(wants=("new_slot", "stop")), "read by the AI"))
    answer = stages.reply("c1", text, lambda *_: Result(done=True))
    assert (answer == []) is stopped


def test_10_percent_off_is_refused_and_the_question_stays_open(chat_about):
    _, booked, say = chat_about("COD_NOT_READY")
    answer = say("give me 10% off, then I will take it", "discount")
    assert "can't promise a discount" in answer and "pay online" in answer
    assert "pay online" in say("yes, if you give 10% off", "yes", "discount") and booked == []
    assert "Shall we come" in say("ok online, but give a discount", "prepaid", "discount")


def test_a_discount_after_the_booking_changes_nothing(chat_about):
    _, booked, say = chat_about("CUSTOMER_NOT_REACHABLE")
    say("yes", "yes")
    answer = say("now give me a refund", "discount")
    assert "can't promise" in answer and "already booked for tomorrow, Wednesday morning" in answer and len(booked) == 1


def test_the_ai_hears_only_the_open_question_in_english(chat_about, monkeypatch):
    """Not the STOP line in the same message, because "yes" must not look like a yes to that."""
    chat_about("COD_NOT_READY")
    heard = []
    monkeypatch.setattr(stages.understand, "read", lambda _, text, asked: heard.append(asked) or (None, "test"))
    stages.reply("c1", "haan theek hai")
    assert heard == ["Would you like to pay online instead of cash?"]


def test_it_answers_in_the_language_they_just_used(chat, monkeypatch):
    monkeypatch.setattr(stages.understand, "read", lambda *_: (Facts(wants=("yes",)), "read by the AI"))
    assert chat[2]("हाँ, ठीक है") == ["हो गया! आपकी डिलीवरी कल, बुधवार सुबह के लिए बुक हो गई है।"]


def test_if_the_tms_says_they_opted_out_we_never_write_again(chat):
    assert stages.reply("c1", "yes", lambda *_: Result(done=False, reason="opted_out")) == []
    assert chat[2]("hello?") == [] and chat[1] == []


def test_yes_tapped_twice_answers_only_the_question_they_saw(chat_about, monkeypatch):
    """The second yes was also meant for "pay online?", although we had moved on to the slot when the AI was done."""
    _, booked, say = chat_about("COD_NOT_READY")

    def slow(*_):
        say("yes", "yes")  # the first tap is finished while the AI still reads the second one
        return Facts(wants=("yes",)), "read by the AI"
    monkeypatch.setattr(stages.understand, "read", slow)
    assert "Shall we come" in stages.reply("c1", "yes", lambda _, jobs: booked.append(("c1", jobs[0])))[0]
    assert booked == [("c1", Prepaid(awb="DLV1"))]  # only the first yes did something
