"""Chat stages: always knows which question it is on, even after a restart."""
from datetime import date, datetime

import pytest

from app.conversation import stages
from app.foundation import india_clock
from app.foundation.handover_shapes import Booking, Facts, Result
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
        return Result(done=True)
    return first, booked, lambda text: stages.reply("c1", text, do)


def at(monkeypatch, day, hour):
    monkeypatch.setattr(india_clock, "now", lambda: datetime(2026, 12, day, hour, tzinfo=INDIA))


def test_the_first_message_offers_an_answer(chat):
    first, booked, _ = chat
    assert "Plum" in first[0] and "tomorrow morning" in first[0]
    assert booked == []  # nothing is booked before the customer says yes


def test_yes_books_exactly_what_was_offered(chat):
    _, booked, say = chat
    assert "booked" in say("Yes!")[0]
    assert booked == [("c1", TOMORROW)]


def test_an_answer_it_cannot_read_repeats_the_question(chat):
    _, booked, say = chat
    assert "tomorrow morning" in say("hmm")[0]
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
    assert "tomorrow morning" in say("yes")[0]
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
