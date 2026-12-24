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
    assert "https://pay/1" in answer and "Shall we come tomorrow, Thursday evening?" in answer
    say("yes", "yes")
    assert jobs == [Prepaid(awb="DLV1"), Booking(awb="DLV1", day=THU, slot="evening")]


def test_the_time_is_remembered_across_another_question(chat):
    say, jobs = chat("CUSTOMER_NOT_REACHABLE")
    assert "pay online" in say("I'll pay online, bring it friday evening", "prepaid", "new_slot", day=FRI, slot="evening")
    assert jobs == [] and "Shall we come Friday evening?" in say("yes", "yes")


def test_the_time_they_name_is_the_time_we_offer(chat):
    say, jobs = chat("CUSTOMER_NOT_REACHABLE")
    assert say("come tomorrow evening", "new_slot", day=THU, slot="evening") == \
        "Thank you. Shall we come tomorrow, Thursday evening?"
    assert "Friday evening" in say("no, friday", "new_slot", day=FRI)  # only the day changed
    assert jobs == []


@pytest.mark.parametrize("day, slot, says, offers", [
    (date(2026, 12, 30), "morning", "within the next 3 days", "Saturday morning"),
    (WEDNESDAY.date(), "morning", "no longer available", "today, Wednesday afternoon")])
def test_a_time_we_cannot_do_gets_the_reason_and_the_nearest_one(chat, day, slot, says, offers):
    say, _ = chat("CUSTOMER_NOT_REACHABLE")
    answer = say("...", "new_slot", day=day, slot=slot)
    assert says in answer and f"Shall we come {offers}?" in answer and "Thank you" not in answer


def test_tomorrow_is_sunday_so_we_offer_monday(chat, monkeypatch):
    say, jobs = chat("CUSTOMER_NOT_REACHABLE")
    monkeypatch.setattr(india_clock, "now", lambda: datetime(2026, 12, 26, 10, tzinfo=INDIA))
    answer = say("come tomorrow evening", "new_slot", day=date(2026, 12, 27), slot="evening")
    assert answer == ("Sorry, we don't deliver on Sundays. We can come on Saturday, Monday or Tuesday. "
                      "Shall we come Monday evening?")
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


def test_who_is_this_gets_an_answer_and_then_our_question(customer):
    riya = customer()
    answer = riya.say("who is this and what parcel is it?", "what_parcel")
    assert answer.startswith("We're the delivery team for your ") and "can't see what is inside" in answer
    assert "Sorry, I didn't" not in answer and "Shall we come tomorrow, Thursday morning?" in answer and riya.booked == []


def test_who_is_this_with_a_time_in_it_does_both(customer):
    riya = customer()
    answer = riya.say("what did I order? come friday evening", "what_parcel", "new_slot", day=date(2026, 12, 25), slot="evening")
    assert "delivery team" in answer and "Shall we come Friday evening?" in answer


@pytest.mark.parametrize("reason", ["ADDRESS_ISSUE", "COD_NOT_READY", "CUSTOMER_REFUSED"])
def test_who_is_this_keeps_every_other_question_open(customer, reason):
    riya = customer(reason)
    before = riya.case()["question"]
    assert "delivery team" in riya.say("which order?", "what_parcel") and riya.case()["question"] == before and riya.did == []


def test_somebody_who_asks_what_it_is_has_not_said_yes_yet(customer):
    riya = customer("CUSTOMER_REFUSED")
    riya.say("I don't want it", "return")
    riya.say("yes, but what is in it?", "yes", "what_parcel")
    assert riya.did == [] and riya.case()["question"] == "return"


def test_after_a_booking_who_is_this_keeps_the_booking(customer):
    riya = customer()
    riya.say("yes", "yes")
    answer = riya.say("what parcel was it?", "what_parcel")
    assert "delivery team" in answer and "already booked for tomorrow, Thursday morning" in answer and len(riya.booked) == 1


def test_asking_it_three_times_still_calls_a_person(customer):
    riya = customer()
    answers = [riya.say("who is this", "what_parcel", "still_wants") for _ in range(3)]
    assert "?" in answers[0] and "?" in answers[1] and "take over from here" in answers[2] and "?" not in answers[2]


ONE_AM = datetime(2026, 12, 24, 1, tzinfo=INDIA)  # Thursday, right after midnight


def test_only_a_clear_yes_books_and_not_the_same_time_again(chat, monkeypatch):
    """Jagjot's own chat on 24 December. "Come at Friday night" twice was booked, and nobody had said yes."""
    monkeypatch.setattr(india_clock, "now", lambda: ONE_AM)
    say, jobs = chat("CUSTOMER_NOT_REACHABLE")
    assert "Shall we come Saturday morning?" in say("noo", "no")
    first = say("come at Friday night", "new_slot", day=FRI, slot="evening")
    assert "Shall we come tomorrow, Friday evening?" in first and "yet" not in first
    second = say("come at Friday night", "new_slot", day=FRI, slot="evening")
    assert second.startswith("It isn't booked yet. Shall we come tomorrow, Friday evening?") and jobs == []
    assert say("yes", "yes") == "Done! Your delivery is booked for tomorrow, Friday evening."
    assert jobs == [Booking(awb="DLV1", day=FRI, slot="evening")]


@pytest.mark.parametrize("wants, time, offer", [
    (("new_slot",), {"bad_slots": ("morning",)}, "Saturday afternoon"),       # "morning is bad"
    (("no",), {"bad_slots": ("morning", "afternoon")}, "Saturday evening"),
    (("new_slot",), {"bad_day": SAT}, "Friday morning"),                      # "not on Saturday"
    (("new_slot",), {"slot": "morning", "bad_slots": ("morning",)}, "Saturday afternoon"),  # the AI put it in both
])
def test_a_time_they_turned_down_is_not_offered_again(chat, wants, time, offer):
    say, _ = chat("CUSTOMER_NOT_REACHABLE")
    say("ok saturday", "new_slot", day=SAT)
    answer = say("that is bad for me", *wants, **time)
    assert answer.startswith("No problem. Shall") and f"Shall we come {offer}?" in answer


def test_a_day_that_is_too_far_gets_the_reason_also_when_they_turn_ours_down(chat):
    say, _ = chat("CUSTOMER_NOT_REACHABLE")
    answer = say("not tomorrow, monday", "new_slot", day=date(2026, 12, 28), bad_day=THU)
    assert answer.startswith("Sorry, we can only come within the next 3 days: on Wednesday, Friday or Saturday. "
                             "Shall we come Saturday morning?")


def test_not_tomorrow_means_the_next_day_after_it(chat):
    say, _ = chat("CUSTOMER_NOT_REACHABLE")
    assert "Shall we come Friday morning?" in say("not tomorrow", "new_slot", bad_day=THU)


@pytest.mark.parametrize("reason, text, wants, starts, asks", [
    ("CUSTOMER_NOT_REACHABLE", "what time exactly?", ("what_time",),
     "We can't promise an exact hour. Morning means after 9 AM.", "Shall we come tomorrow, Thursday morning?"),
    ("CUSTOMER_NOT_REACHABLE", "nobody called me!!", ("complaint",), "Sorry about that. Shall", "tomorrow, Thursday morning?"),
    ("CUSTOMER_NOT_REACHABLE", "I'll tell you later", ("not_sure",), "No problem, take your time. Shall", "tomorrow, Thursday morning?"),
    ("CUSTOMER_NOT_REACHABLE", "thanks", ("thanks",), "You're welcome. Shall", "tomorrow, Thursday morning?"),
    ("FUTURE_DELIVERY_REQUESTED", "next week", ("far_day",), "Sorry, we can only come within the next 3 days: on Wednesday, Thursday, Friday or Saturday. Shall", "Saturday morning?"),
    ("CUSTOMER_NOT_REACHABLE", "can't it be after 2 Jan?", ("new_slot",), "Please tell us which day and time suits you. We can come on Wednesday, Thursday, Friday or Saturday. Shall", "Saturday morning?"),
    ("ADDRESS_ISSUE", "my address is right", ("address_ok",), "Thank you, we'll keep your address as it is. Shall", "tomorrow, Thursday morning?"),
    ("ADDRESS_ISSUE", "address is right, come another day", ("address_ok", "new_slot"), "Thank you, we'll keep your address", "Saturday morning?"),
    ("COD_NOT_READY", "no, cash only", ("no", "keep_cash"), "No problem, you can pay in cash. Shall", "tomorrow, Thursday morning?"),
    ("COD_NOT_READY", "cash only", ("keep_cash",), "No problem, you can pay in cash. Shall", "tomorrow, Thursday morning?"),
    ("COD_NOT_READY", "card on delivery?", ("how_to_pay",), "You can pay online with a link that we send you. Would you like to pay online", ""),
    ("CUSTOMER_NOT_REACHABLE", "leave it with the guard", ("special_wish",), "Sorry, we can't promise that. Shall", "tomorrow, Thursday morning?"),
    ("CUSTOMER_REFUSED", "it was damaged", ("complaint",), "Sorry about that. Do you still want the parcel?", ""),
    ("CUSTOMER_REFUSED", "I didn't refuse, bring it", ("complaint", "still_wants"), "Sorry about that. Shall", "tomorrow, Thursday morning?"),
])
def test_what_they_say_gets_an_answer_and_books_nothing(chat, reason, text, wants, starts, asks):
    say, jobs = chat(reason)
    answer = say(text, *wants)
    assert answer.startswith(starts) and asks in answer and jobs == []


@pytest.mark.parametrize("text, wants, starts, offer", [
    ("ok but when", ("yes", "what_time"), "We can't promise an exact hour. Morning means after 9 AM. Shall", "tomorrow, Thursday morning?"),
    ("ok I'll tell you later", ("yes", "not_sure"), "No problem, take your time. Shall", "tomorrow, Thursday morning?"),
    ("yes, but next week", ("yes", "far_day"), "Sorry, we can only come within the next 3 days: on Wednesday, Thursday, Friday or Saturday. Shall", "Saturday morning?"),
    ("yes, but leave it with the guard", ("yes", "special_wish"), "Sorry, we can't promise that. Shall", "tomorrow, Thursday morning?"),
    ("yes but not in the morning", ("yes",), "No problem. Shall", "tomorrow, Thursday afternoon?"),
])
def test_a_yes_with_a_but_books_nothing(chat, text, wants, starts, offer):
    say, jobs = chat("CUSTOMER_NOT_REACHABLE")
    answer = say(text, *wants, bad_slots=("morning",) if "not in the" in text else ())
    assert answer.startswith(starts) and f"Shall we come {offer}" in answer and jobs == []


def test_an_hour_is_answered_for_the_slot_we_offer_or_booked(chat):
    say, jobs = chat("CUSTOMER_NOT_REACHABLE")
    assert say("friday between 5 and 6?", "new_slot", "what_time", day=FRI, slot="evening").startswith(
        "We can't promise an exact hour. Evening means after 4 PM. Shall we come Friday evening?")
    done = say("ok yes, 5 pm", "yes", "what_time", slot="evening")
    assert done == "Done! Your delivery is booked for Friday evening. We can't promise an exact hour. Evening means after 4 PM."
    assert say("so what time?", "what_time") == ("We can't promise an exact hour. Evening means after 4 PM. "
                                                  "Your delivery is already booked for Friday evening.")
    assert say("thanks", "thanks") == "You're welcome. See you Friday evening." and len(jobs) == 1


def test_cash_after_the_link_is_checked_by_a_person_and_the_time_stays(customer):
    riya = customer("COD_NOT_READY")
    riya.say("yes", "yes")  # now the TMS has it as an online payment
    answer = riya.say("no, I want cash only", "no", "keep_cash")
    assert answer.startswith("Your order is already set to online payment, and we can't change that here. Shall we come")
    assert "Shall we come tomorrow" in answer and riya.booked == []
    with open_file() as db:
        assert "cash" in db.execute("SELECT needs_person FROM cases").fetchone()[0]


def test_the_address_is_right_is_a_yes_when_we_read_back_the_new_one(customer):
    riya = customer("ADDRESS_ISSUE")
    riya.say("Flat 12, Test Towers, Model Road, near City Bank, 560034", "new_address")
    assert "your new address is saved" in riya.say("yes the address is right", "address_ok")
    assert riya.did == ["ADDRESS_UPDATED"]


def test_an_address_in_the_message_always_beats_the_address_is_right(customer):
    """The AI sees "[address] no is [address] address: [address]" and once took that for "my address is right"."""
    riya = customer("ADDRESS_ISSUE")
    answer = riya.say("House no is missing. Full address: Flat 12, Test Towers, Model Road, landmark City Bank, 560034", "address_ok")
    assert "Is this your new address" in answer and "keep your address" not in answer
    riya.say("yes, correct", "yes", "address_ok")
    assert riya.did == ["ADDRESS_UPDATED"]


def test_the_address_is_right_forgets_a_half_new_one(customer):
    riya = customer("ADDRESS_ISSUE")
    riya.say("near City Bank", "new_address")
    assert "keep your address as it is. Shall we come" in riya.say("no, the old address is right", "address_ok")
    riya.say("yes", "yes")
    assert riya.did == ["REATTEMPT_SCHEDULED"]


def test_a_yes_after_we_said_what_we_cannot_promise_is_a_yes(chat):
    say, jobs = chat("CUSTOMER_NOT_REACHABLE")
    say("ok but call me before", "yes", "special_wish")
    assert say("ok, but do call", "yes", "special_wish") == "Done! Your delivery is booked for tomorrow, Thursday morning. Sorry, we can't promise that."
    assert len(jobs) == 1


@pytest.mark.parametrize("said", [[("keep_cash",), ("yes",)], [("yes", "keep_cash")]])  # in two messages, or in one
def test_the_desk_still_knows_about_the_cash_after_the_booking(customer, said):
    riya = customer("COD_NOT_READY")
    riya.say("yes", "yes")
    answers = " ".join(riya.say("ok, but only cash", *wants) for wants in said)
    assert "is booked for" in answers and "already set to online payment" in answers
    with open_file() as db:
        assert "cash" in db.execute("SELECT needs_person FROM cases").fetchone()[0]


def test_yes_and_cash_in_one_message_books_and_answers(chat):
    say, jobs = chat("COD_NOT_READY")
    say("no", "no")
    assert say("yes, I'll pay cash", "yes", "keep_cash") == \
        "Done! Your delivery is booked for tomorrow, Thursday morning. No problem, you can pay in cash."


def test_answering_their_question_is_not_going_in_circles(customer):
    riya = customer()
    for text, *wants in (("who is this?", "what_parcel"), ("ok but when?", "yes", "what_time"), ("any discount?", "discount"),
                         ("best phone?", "off_topic"), ("extra charge?", "ask_brand")):
        assert "Shall we come tomorrow, Thursday morning?" in riya.say(text, *wants)
    riya.say("wat", "unclear"), riya.say("hmm", "unclear")
    assert "take over from here" in riya.say("wat", "unclear")


def test_a_remark_never_hides_a_stop_or_an_insult(chat):
    say, jobs = chat("CUSTOMER_NOT_REACHABLE")
    assert say("nobody called, idiots", "complaint", "abuse").startswith("We're sorry for the trouble.")


RULES = ("We deliver Monday to Saturday, in the morning, afternoon or evening, within the next 3 days. "
         "You can change the time later, just write to us here.")
LATER = "Yes, you can change the time later, just write to us here."
ASK_PLUM = "Sorry, we don't know that. Please ask Plum."


@pytest.mark.parametrize("reason, wants, starts", [
    ("CUSTOMER_NOT_REACHABLE", ("our_rules",), f"{RULES} Shall we come tomorrow, Thursday morning?"),
    ("CUSTOMER_NOT_REACHABLE", ("our_rules", "change_later"), f"{RULES} Shall we come tomorrow, Thursday morning?"),
    ("CUSTOMER_NOT_REACHABLE", ("change_later",), f"{LATER} Shall we come tomorrow, Thursday morning?"),
    ("CUSTOMER_NOT_REACHABLE", ("ask_brand",), f"{ASK_PLUM} Shall we come tomorrow, Thursday morning?"),
    ("CUSTOMER_REFUSED", ("ask_brand",), f"{ASK_PLUM} Do you still want the parcel?"),
    ("CUSTOMER_NOT_REACHABLE", ("ask_brand", "discount"), "Sorry, we can't promise a discount, a refund or free delivery. Shall"),
    ("CUSTOMER_NOT_REACHABLE", ("yes", "our_rules"), f"{RULES} Shall we come tomorrow, Thursday morning?"),
    ("CUSTOMER_NOT_REACHABLE", ("yes", "ask_brand"), f"{ASK_PLUM} Shall we come tomorrow, Thursday morning?"),
    ("COD_NOT_READY", ("yes", "ask_brand"), f"{ASK_PLUM} Would you like to pay online instead of cash?"),
])
def test_a_question_about_the_rules_gets_an_answer_and_does_nothing(chat, reason, wants, starts):
    say, jobs = chat(reason)
    assert say("...", *wants).startswith(starts) and jobs == []


def test_do_you_deliver_on_sunday_gets_the_reason_once(chat):
    say, _ = chat("CUSTOMER_NOT_REACHABLE")
    answer = say("why not sunday?", "our_rules", "new_slot", day=date(2026, 12, 27))
    assert "Monday to Saturday" not in answer and "3 days" in answer  # on a Wednesday, Sunday is also too far away
    assert say("do you come on saturday?", "our_rules", "new_slot", day=SAT) == \
        f"{RULES} Shall we come Saturday morning?"


@pytest.mark.parametrize("wants, says", [(("our_rules", "new_slot"), "Monday to Saturday"), (("our_rules", "far_day"), "Sorry, we can only come")])
def test_the_three_days_are_said_only_once(chat, wants, says):
    say, _ = chat("CUSTOMER_NOT_REACHABLE")
    answer = say("sunday or monday, which days do you deliver?", *wants)
    assert says in answer and answer.count("3 days") == 1


@pytest.mark.parametrize("wants", [("yes",), ("yes", "ask_brand")])
def test_a_yes_right_after_we_answered_their_question_is_a_yes(chat, wants):
    say, jobs = chat("CUSTOMER_NOT_REACHABLE")
    say("ok, is there any charge?", "yes", "ask_brand")
    assert say("ok yes", *wants) == "Done! Your delivery is booked for tomorrow, Thursday morning." and len(jobs) == 1


def test_yes_and_can_i_change_it_later_books_and_answers(chat):
    say, jobs = chat("CUSTOMER_NOT_REACHABLE")
    assert say("yes. can I change it later?", "yes", "change_later") == \
        f"Done! Your delivery is booked for tomorrow, Thursday morning. {LATER}"
    assert say("and the day too?", "change_later") == f"{LATER} Your delivery is already booked for tomorrow, Thursday morning."
    assert len(jobs) == 1


def test_a_return_waits_until_their_question_about_the_money_is_answered(customer):
    riya = customer("CUSTOMER_REFUSED")
    riya.say("I don't want it", "return")
    assert "Please ask " in riya.say("yes, when do I get my money?", "yes", "ask_brand") and riya.did == []
    riya.say("yes", "yes")
    assert riya.did == ["RTO_CONFIRMED"]
    answer = riya.say("when do I get my money?", "ask_brand")
    assert "Please ask " in answer and "already going back" in answer


def test_a_question_about_the_rules_is_not_going_in_circles(customer):
    riya = customer()
    assert "take over" not in "".join(riya.say("which days?", want) for want in ("our_rules", "change_later", "our_rules", "our_rules"))


def test_a_time_they_turned_down_is_never_offered_again(customer):
    """Jagjot's own chat on 24 December: he said no to Saturday evening, and got it offered two more times."""
    riya = customer()
    riya.say("on friday night", "new_slot", "night", day=FRI, slot="evening")
    offers = [riya.say(text, *wants) for text, *wants in (("noo", "no"), ("noo", "no"), ("yess", "yes"))]
    assert offers[0] == "No problem. Shall we come Saturday evening?" and offers[1] == "Do you still want the parcel?"
    assert offers[2] == ("Please tell us which day and time suits you. We can come on Wednesday, Thursday, Friday or Saturday. "
                         "Shall we come Saturday afternoon?")
    assert "take over from here" in riya.say("no", "no") and riya.booked == []  # the third no: we have nothing better


def test_a_time_they_turned_down_comes_back_when_they_name_it(customer):
    riya = customer()
    riya.say("no", "no")
    assert "Shall we come tomorrow, Thursday morning?" in riya.say("ok tomorrow morning then", "new_slot", day=THU, slot="morning")
    riya.say("yes", "yes")
    assert riya.booked == [(24, "morning")] and riya.case()["refused"] is None


def test_a_bad_part_of_the_day_stays_bad(customer):
    riya = customer()
    riya.say("mornings are bad", "new_slot", bad_slots=("morning",))
    for text, *wants in (("not that day", "no"), ("what else?", "no")):
        assert "morning" not in riya.say(text, *wants)


def test_night_is_explained_once_and_is_no_yes(customer):
    riya = customer()
    first = riya.say("come at night", "new_slot", "night", slot="evening")
    assert first == ("We don't come at night. Our last slot is the evening, after 4 PM. Shall we come tomorrow, Thursday evening?")
    again = riya.say("come at night", "new_slot", "night", slot="evening")
    assert again == "It isn't booked yet. Shall we come tomorrow, Thursday evening? Reply yes to confirm, or tell us a better time."
    ravi = customer(awb="DLV10")
    assert "Our last slot" in ravi.say("yes but come late", "yes", "night") and ravi.booked == []
    ravi.say("ok yes", "yes")
    assert ravi.booked == [(24, "morning")]


def test_away_for_longer_than_we_can_wait(customer):
    """First the days we have, then a return, and only then a person. The same sentence never comes twice."""
    riya = customer("FUTURE_DELIVERY_REQUESTED")
    assert "within the next 3 days" in riya.say("I'm in Dubai till 2 January", "far_day")
    assert riya.say("how? I'm not in India", "far_day") == \
        "Sorry, we can't keep the parcel that long. Shall we send the parcel back to the seller? Reply yes to confirm."
    ravi = customer("FUTURE_DELIVERY_REQUESTED", awb="DLV10")
    ravi.say("I'm in Dubai", "far_day"), ravi.say("till January", "far_day")
    assert "take over from here" in ravi.say("no, keep it till January", "no", "far_day") and ravi.did == []
    riya.say("ok send it back", "yes", "return")
    assert riya.did == ["RTO_CONFIRMED"]


def test_how_to_answer_is_explained_once(customer):
    riya = customer()
    assert "Reply yes to confirm" in riya.first
    assert riya.say("friday evening", "new_slot", day=FRI, slot="evening") == "Thank you. Shall we come Friday evening?"
    assert riya.say("no, afternoon", "new_slot", slot="afternoon") == "Shall we come Friday afternoon?"
    arjun = customer("CUSTOMER_REFUSED", awb="DLV10")  # his first question is another one
    assert arjun.say("yes I want it", "yes").endswith("Reply yes to confirm, or tell us a better time.")


def test_your_last_day_after_all_is_offered_and_not_given_to_a_person(customer):
    """A real chat: "next week", then "OK, whichever is your last day". The AI reads that as a date, but we do have a day."""
    riya = customer("FUTURE_DELIVERY_REQUESTED")
    riya.say("I'm away till next week", "far_day")
    assert "can't keep the parcel that long" in riya.say("I said next week", "far_day")
    assert riya.say("I do want it", "still_wants").startswith("Please tell us which day and time suits you. We can come on ")
    assert "Shall we come Saturday" in riya.say("ok whatever your last day is", "new_slot", day=date(2026, 12, 30))
    riya.say("yes", "yes")
    assert [day for day, _ in riya.booked] == [26]


def test_the_same_answer_never_comes_twice_in_a_row(customer):
    """A real chat: "after 7", "8pm ok?", "but I said after 7 only"."""
    riya = customer()
    answers = [riya.say(text, *wants, slot="evening") for text, *wants in (
        ("can you come after 7", "new_slot", "night"), ("8 pm ok?", "new_slot", "night"), ("but I said after 7 only", "new_slot"))]
    assert "We don't come at night" in answers[0] and "It isn't booked yet" in answers[1] and "can't promise an exact hour" in answers[2]
    ravi = customer(awb="DLV10")
    answers = [ravi.say(text, "new_slot", "what_time", slot="evening") for text in ("come at 5 pm", "not that late, I said 5")]
    assert "can't promise an exact hour" in answers[0] and "It isn't booked yet" in answers[1]


def test_change_it_without_a_time_asks_which_time(customer):
    riya = customer()
    riya.say("yes", "yes")
    answer = riya.say("no, change it", "new_slot")
    assert answer.startswith("Please tell us which day and time suits you. We can come on ") and riya.booked == [(24, "morning")]


def test_a_reason_is_not_repeated_word_for_word_either(customer):
    riya = customer()
    riya.say("hello", "unclear")
    answers = [riya.say(text, "new_slot", day=date(2026, 12, 30)) for text in ("come on the 30th", "the last day you have", "the last day")]
    assert "within the next 3 days" in answers[0] and "It isn't booked yet. Shall we come Saturday" in answers[1]
    assert answers[2] != answers[1]


def test_haan_and_our_time_books_and_our_time_alone_does_not(customer):
    riya, ravi = customer(), customer(awb="DLV10")
    ravi.say("tomorrow morning", "new_slot", day=THU, slot="morning")
    assert ravi.booked == []
    riya.say("haan, kal subah bhejo", "new_slot", day=THU, slot="morning")
    assert riya.booked == [(24, "morning")]


SUN = date(2026, 12, 27)
NO_SUNDAY_NIGHT = "Sorry, we don't deliver on Sundays or at night. Our last slot is the evening, after 4 PM."


@pytest.fixture
def on_thursday(customer, clock):
    """A customer on Thursday 24 December at 3 PM. Then Sunday is near enough, so only the Sunday rule is in the way."""
    clock.now = datetime(2026, 12, 24, 15, tzinfo=INDIA)
    return customer("COD_NOT_READY")


def test_the_reason_for_an_impossible_day_is_said_once(on_thursday):
    """Jagjot's own chat on 24 December: "you cannot deliver on Sunday or at night ?" got the whole Sunday message again."""
    riya = on_thursday
    riya.say("no", "no")
    assert "don't deliver on Sundays" in riya.say("come on Sunday evening", "new_slot", day=SUN, slot="evening")
    answer = riya.say("what are your rules?", "our_rules")
    assert answer.startswith(RULES) and "Sundays" not in answer and answer.endswith("Shall we come Saturday evening?")
    assert "Sundays" not in riya.say("in the afternoon then", "new_slot", slot="afternoon")
    assert "don't deliver on Sundays" in riya.say("no, on Sunday", "new_slot", day=SUN)  # they name it again, so we say it again


def test_sunday_and_night_are_answered_together(on_thursday):
    riya = on_thursday
    riya.say("no", "no")
    assert riya.say("come at Sunday night", "new_slot", "night", day=SUN, slot="evening") == f"{NO_SUNDAY_NIGHT} Shall we come Saturday evening?"
    answer = riya.say("you cannot deliver on Sunday or at night ?", "our_rules", "night", day=SUN)
    assert answer == f"{RULES} Shall we come Saturday evening?"  # they have just read the other one
    riya.say("yes", "yes")
    assert riya.booked == [(26, "evening")]


@pytest.mark.parametrize("wants, day, starts", [
    (("our_rules", "night"), SUN, NO_SUNDAY_NIGHT), (("our_rules", "night", "new_slot"), SUN, NO_SUNDAY_NIGHT),
    (("our_rules",), SUN, "Sorry, we don't deliver on Sundays. "), (("our_rules", "night"), None, "We don't come at night. ")])
def test_a_question_about_one_rule_gets_that_rule(on_thursday, wants, day, starts):
    on_thursday.say("no", "no")
    answer = on_thursday.say("...", *wants, day=day)
    assert answer.startswith(starts) and "Monday to Saturday" not in answer and answer.count("Sundays") <= 1 and on_thursday.did == []


def test_the_same_impossible_wish_twice_is_not_answered_with_the_same_words(on_thursday):
    on_thursday.say("no", "no")
    first, second = (on_thursday.say("come Sunday night", "new_slot", "night", day=SUN, slot="evening") for _ in range(2))
    assert first != second and "It isn't booked yet" in second and on_thursday.booked == []


@pytest.mark.parametrize("text, wants", [
    ("ok what days do you come", ("yes", "our_rules")), ("ok but is there a charge?", ("yes", "ask_brand")), ("haan par kitne baje", ("yes", "what_time")),
    ("ok will he call me first?", ("yes", "special_wish")), ("ok what days do you come", ("yes",)), ("ठीक है पर कब आओगे", ("yes", "what_time")), ("sari, eppo varuvinga", ("yes", "what_time"))])
def test_a_message_that_asks_something_never_books(customer, text, wants):
    """My own test chat on 24 December: "ok what days do you come", right after we had told the rules, was booked."""
    riya = customer()
    for _ in range(3):
        riya.say(text, *wants)
        assert riya.booked == []
    riya.say("yes", "yes")
    assert riya.booked == [(24, "morning")] or riya.case()["stage"] == "handed"


def test_two_wishes_we_cannot_promise_do_not_get_the_same_words(customer):
    arjun = customer("COD_NOT_READY")
    first, second = arjun.say("he had no change", "special_wish"), arjun.say("will he bring change this time?", "special_wish")
    assert "can't promise that" in first and second == "Would you like to pay online instead of cash?"


def test_why_not_is_a_yes(customer):
    riya, ravi = customer(), customer(awb="DLV10")
    riya.say("sure, why not?", "yes"), ravi.say("haan kyun nahi", "yes")
    assert riya.booked == [(24, "morning")] == ravi.booked


def test_after_sundays_or_at_night_the_sunday_reason_does_not_come_back(on_thursday):
    riya = on_thursday
    riya.say("no", "no")
    riya.say("come at Sunday night", "new_slot", "night", day=SUN, slot="evening")
    assert riya.say("you cannot deliver on Sunday or at night ?", "our_rules") == f"{RULES} Shall we come Saturday evening?"


@pytest.mark.parametrize("wants, day", [(("our_rules",), None), (("yes", "our_rules"), SAT), (("yes", "our_rules"), FRI)])
def test_a_day_in_a_question_is_no_new_wish(on_thursday, wants, day):
    riya = on_thursday
    riya.say("no", "no")
    riya.say("come on sunday", "new_slot", day=SUN)
    assert riya.say("ok what days do you come", *wants, day=day) == f"{RULES} Shall we come Saturday morning?" and riya.booked == []
