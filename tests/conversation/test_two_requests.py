"""Two requests in one message: does both, payment first, and keeps the time they named."""
from datetime import date, datetime

import pytest

from app.conversation import stages
from app.conversation.two_requests import new_wish, next_step
from app.foundation import india_clock
from app.foundation.handover_shapes import Booking, Facts, Prepaid, Result, Step
from app.foundation.india_clock import INDIA
from app.timeline import mask_saved
from app.timeline.one_file import open_file

WEDNESDAY = datetime(2026, 12, 23, 10, tzinfo=INDIA)
THU, FRI, SAT = (date(2026, 12, d) for d in (24, 25, 26))


def test_payment_comes_before_the_slot():
    assert next_step("pay_online", {"prepaid", "new_slot"}) == Step(do="prepaid")
    assert next_step("slot", {"prepaid", "new_slot"}) == Step(ask="pay_online")


def test_an_answer_to_a_question_they_had_not_seen_does_nothing():
    assert next_step("return", {"yes"}, seen=False) == Step(ask="return")
    assert next_step("return", {"return"}, seen=False) == Step(ask="return")
    assert next_step("pay_online", {"yes"}, seen=False) == Step(ask="pay_online")


def test_the_two_halves_of_a_wish_are_kept():
    assert new_wish((None, None), {"new_slot"}, None, "evening", WEDNESDAY) == (None, "evening")
    assert new_wish((None, "evening"), {"new_slot"}, FRI, None, WEDNESDAY) == (FRI, "evening")
    assert new_wish((FRI, "evening"), {"new_slot"}, SAT, "morning", WEDNESDAY) == (SAT, "morning")
    assert new_wish((FRI, "evening"), {"yes"}, None, None, WEDNESDAY) == (FRI, "evening")


@pytest.mark.parametrize("wants", [{"new_slot"}, {"no"}])
def test_another_time_without_saying_which_gets_the_last_day_we_can_offer(wants):
    assert new_wish((None, None), wants, None, None, WEDNESDAY)[0] == SAT


@pytest.fixture
def chat(tmp_path, monkeypatch):
    monkeypatch.setenv("RECORDS_FILE", str(tmp_path / "records.db"))
    monkeypatch.setattr(india_clock, "now", lambda: WEDNESDAY)
    jobs = []

    def start(reason):
        with open_file() as db:
            db.execute("INSERT INTO cases (id, awb, brand, reason, language, stage, opened_at) "
                       "VALUES ('c1', 'DLV1', 'Plum', ?, 'en', 'new', 'now')", [reason])
        mask_saved.remember("c1", {})
        stages.start("c1")

        def say(text, *wants, **time):
            monkeypatch.setattr(stages.understand, "read", lambda *_: (Facts(wants=wants, **time), "test"))
            return stages.reply("c1", text, lambda _, new: jobs.extend(new) or Result(done=True, link="https://pay/1"))[0]
        return say, jobs
    return start


def test_pay_online_and_bring_it_tomorrow_evening(chat):
    say, jobs = chat("COD_NOT_READY")
    answer = say("I'll pay online, bring it tomorrow evening", "prepaid", "new_slot", day=THU, slot="evening")
    assert "https://pay/1" in answer and "Shall we come tomorrow evening?" in answer
    say("yes", "yes")
    assert jobs == [Prepaid(awb="DLV1"), Booking(awb="DLV1", day=THU, slot="evening")]


def test_the_time_is_remembered_across_another_question(chat):
    say, jobs = chat("CUSTOMER_NOT_REACHABLE")
    assert "pay online" in say("I'll pay online, bring it friday evening", "prepaid", "new_slot", day=FRI, slot="evening")
    assert jobs == [] and "Shall we come Friday evening?" in say("yes", "yes")


def test_the_time_they_name_is_the_time_we_offer(chat):
    say, jobs = chat("CUSTOMER_NOT_REACHABLE")
    assert say("come tomorrow evening", "new_slot", day=THU, slot="evening") == \
        "Thank you. Shall we come tomorrow evening? Reply yes to confirm."
    assert "Friday evening" in say("no, friday", "new_slot", day=FRI)  # only the day changed
    assert jobs == []


@pytest.mark.parametrize("day, slot, says, offers", [
    (date(2026, 12, 30), "morning", "within the next 3 days", "Saturday morning"),
    (WEDNESDAY.date(), "morning", "no longer available", "today afternoon")])
def test_a_time_we_cannot_do_gets_the_reason_and_the_nearest_one(chat, day, slot, says, offers):
    say, _ = chat("CUSTOMER_NOT_REACHABLE")
    answer = say("...", "new_slot", day=day, slot=slot)
    assert says in answer and f"Shall we come {offers}?" in answer and "Thank you" not in answer


def test_tomorrow_is_sunday_so_we_offer_monday(chat, monkeypatch):
    say, jobs = chat("CUSTOMER_NOT_REACHABLE")
    monkeypatch.setattr(india_clock, "now", lambda: datetime(2026, 12, 26, 10, tzinfo=INDIA))
    answer = say("come tomorrow evening", "new_slot", day=date(2026, 12, 27), slot="evening")
    assert answer == "Sorry, we don't deliver on Sundays. Shall we come Monday evening? Reply yes to confirm."
    say("yes", "yes")
    assert jobs == [Booking(awb="DLV1", day=date(2026, 12, 28), slot="evening")]


def test_yes_but_on_friday(chat):
    say, jobs = chat("CUSTOMER_NOT_REACHABLE")
    assert "Shall we come Friday morning?" in say("yes, but on friday", "yes", day=FRI) and jobs == []


def test_no_to_our_time_offers_another_one_and_then_asks_if_they_want_it(chat):
    say, _ = chat("CUSTOMER_NOT_REACHABLE")
    assert "Shall we come Saturday morning?" in say("no", "no")
    assert "Do you still want the parcel?" in say("no", "no")
    assert "send the parcel back" in say("no", "no")
