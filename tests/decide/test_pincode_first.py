"""Pincode check first: nobody confirms an address that we can't deliver to, and the city is never a guess."""
import pytest

from app.decide import pincode_first
from app.decide.pincode_first import Draft, city_of, look, step
from app.foundation.handover_shapes import Step
from app.understand.read_address import Found
from tests.conversation.read_back import HOME

STREET = Found(house="Flat 12, Test Towers", landmark="City Bank")
WHOLE = Found(house="Flat 12, Test Towers", landmark="City Bank", pincode="560034")


@pytest.mark.parametrize("pincode, city", [("110001", "Delhi"), ("226010", "Lucknow"), ("302001", "Jaipur"), ("400013", "Mumbai"),
                                           ("411001", "Pune"), ("500001", "Hyderabad"), ("560034", "Bengaluru"),
                                           ("600001", "Chennai"), ("641001", "Coimbatore"), ("800001", "Patna"), ("194101", None)])
def test_the_first_three_digits_give_the_city_and_we_never_guess_one(pincode, city):
    assert city_of(pincode) == city


@pytest.mark.parametrize("found, asks", [(Found(landmark="City Bank"), "house"), (Found(house="Flat 12"), "landmark"),
                                         (STREET, "pincode"), (WHOLE, "confirm_address")])
def test_it_asks_for_one_missing_part_at_a_time(found, asks):
    assert step("address", {"new_address"}, Draft(found, new=True)).ask == asks


def test_a_yes_saves_only_the_address_they_just_saw():
    assert step("confirm_address", {"yes"}, Draft(WHOLE)) == Step(do="new_address")
    assert step("confirm_address", {"yes", "new_address"}, Draft(WHOLE, new=True)) == Step(ask="confirm_address", lead="thanks")
    assert step("confirm_address", {"yes", "new_address"}, Draft(WHOLE)).do is None  # they changed something we couldn't read
    assert step(None, {"yes"}, Draft(WHOLE)) is None  # they had not seen the question yet
    assert step("confirm_address", {"yes"}, Draft()).do is None  # a restart lost it


def test_a_no_asks_what_is_wrong():
    assert step("confirm_address", {"no"}, Draft(WHOLE)) == Step(ask="right_address")


def test_the_first_wrong_pincode_asks_for_another_and_the_second_lets_them_choose():
    assert step("pincode", {"new_address"}, Draft(STREET, 1, "pincode_not_served", new=True)) == \
        Step(ask="pincode", lead="pincode_not_served")
    assert step("pincode", {"new_address"}, Draft(STREET, 2, "pincode_wrong", new=True)) == \
        Step(ask="pincode_or_return", lead="pincode_wrong")


def test_a_message_about_something_else_is_not_ours():
    assert step("slot", {"new_slot"}, Draft()) is None and step("address", {"no"}, Draft()) is None


def test_it_reads_the_parts_from_several_messages(customer):
    riya = customer("ADDRESS_ISSUE")
    for text, question in (("landmark City Bank", "address"), ("Flat 12, Test Towers", "house"), ("560034", "pincode")):
        draft = look(riya.case(), text, question, {"new_address"})
    assert draft.found == WHOLE and draft.problem is None


@pytest.mark.parametrize("bad, reason", [("999999", "pincode_not_served"), ("56003", "pincode_wrong")])
def test_a_wrong_pincode_is_never_kept(customer, bad, reason):
    case = customer("ADDRESS_ISSUE").case()
    draft = look(case, f"Flat 12, Test Towers, near City Bank, pincode {bad}", "address", {"new_address"})
    assert (draft.found, draft.wrong, draft.problem) == (STREET, 1, reason)
    assert look(case, bad, "pincode", {"unclear"}).wrong == 2  # the same one again also counts


def test_when_the_tms_does_not_answer_the_pincode_is_not_blamed(customer, tms):
    riya = customer("ADDRESS_ISSUE")
    tms.down = True
    answer = riya.say(HOME, "new_address")
    assert "couldn't check that pincode" in answer and "can't deliver" not in answer
    tms.down = False
    assert "Is this your new address" in riya.say("560034", "new_address")
    assert riya.case()["needs_person"] is None


def test_wrong_twice_lets_them_choose_and_the_desk_can_see_it(customer):
    riya = customer("ADDRESS_ISSUE")
    first = riya.say("Flat 12, Test Towers, near City Bank, 999999", "new_address")
    assert first == ("Sorry, we can't deliver to that pincode. We need one that we can deliver to. "
                     "Please send your 6-digit pincode.")
    assert "another pincode, or shall we send the parcel back?" in riya.say("99999", "new_address")
    assert "wrong twice" in riya.case()["needs_person"]
    assert [what for what in riya.steps() if "wrong" in what] == ["wrong pincode, number 1", "wrong pincode, number 2"]
    assert riya.did == []


def test_after_wrong_twice_another_pincode_still_works(customer):
    riya = customer("ADDRESS_ISSUE")
    for text in ("Flat 12, Test Towers, near City Bank, 999999", "999999", "560034"):
        answer = riya.say(text, "new_address")
    assert "Is this your new address" in answer
    riya.say("yes", "yes")
    assert riya.did == ["ADDRESS_UPDATED"] and riya.case()["needs_person"] is None


def test_after_wrong_twice_a_return_still_needs_its_own_yes(customer):
    riya = customer("ADDRESS_ISSUE")
    for text in ("Flat 12, Test Towers, near City Bank, 999999", "999999"):
        riya.say(text, "new_address")
    assert "another pincode" in riya.say("yes", "yes")  # a yes to two choices says nothing
    assert "Shall we send the parcel back" in riya.say("send it back", "return") and riya.did == []
    assert "6-digit pincode" in riya.say("no, wait", "no") and "Shall we come" not in riya.say("I want it", "still_wants")
    riya.say("send it back", "return")
    assert "sending the parcel back" in riya.say("yes", "yes") and riya.did == ["RTO_CONFIRMED"]


def test_a_city_we_do_not_know_goes_to_a_person(customer, tms):
    tms.served.add("194101")
    riya = customer("ADDRESS_ISSUE")
    assert "take over from here" in riya.say("Flat 12, Test Towers, near City Bank, 194101", "new_address")
    assert "city" in riya.case()["needs_person"] and riya.did == []


def test_a_wish_for_a_time_does_not_make_us_forget_the_address(customer):
    riya = customer("ADDRESS_ISSUE")
    riya.say("the address is wrong", "new_address")
    assert "house number" in riya.say("and come friday evening", "new_slot", day=None, slot="evening")
    assert "Shall we come" in riya.say("no, the old one is fine, just come friday evening", "no", "new_slot", slot="evening")


def test_the_draft_is_forgotten_once_the_tms_has_it(customer):
    riya = customer("ADDRESS_ISSUE")
    riya.say(HOME, "new_address")
    riya.say("yes", "yes")
    assert pincode_first._drafts == {}


def test_after_a_city_we_do_not_know_a_yes_books_nothing_at_the_old_address(customer, tms):
    tms.served.add("194101")
    riya = customer()
    assert "Shall we come" in riya.first
    riya.say("Flat 12, Test Towers, near City Bank, 194101", "new_address")
    assert "with our team" in riya.say("ok, yes", "yes") and riya.did == []


@pytest.mark.parametrize("text", ["Flat 12, Test Towers, near City Bank, Bengaluru 560034", "Flat 12, Test Towers, bangalore, near City Bank, 560034",
                                  "Flat 12, Test Towers, near City Bank in Bengaluru, 560034", "Flat 12, Test Towers, बेंगलुरु, near City Bank, 560034",
                                  "Flat 12, Test Towers, landmark City Bank Bengaluru, 560034", "Flat 12, Test Towers, city Bengaluru, and landmark City Bank, 560034"])
def test_the_city_stands_in_the_address_only_once(customer, text):
    riya = customer("ADDRESS_ISSUE")
    assert "Is this your new address: Flat 12, Test Towers, City Bank, Bengaluru 560034?" in riya.say(text, "new_address")


def test_a_landmark_given_twice_stands_there_once(customer):
    riya = customer("ADDRESS_ISSUE")
    assert ": Flat 12, Test Towers, City Bank, Bengaluru 560034?" in riya.say("Flat 12, Test Towers, City Bank, landmark City Bank, 560034", "new_address")


def test_a_landmark_with_a_city_in_its_name_stays(customer):
    riya = customer("ADDRESS_ISSUE")
    assert "Hotel Bangalore, Bengaluru 560034" in riya.say("Flat 12, Test Towers, near Hotel Bangalore, 560034", "new_address")


def test_a_street_with_a_city_in_its_name_stays(customer):
    riya = customer("ADDRESS_ISSUE")
    assert "Flat 12, Mumbai Road, City Bank, Bengaluru 560034" in riya.say("Flat 12, Mumbai Road, near City Bank, 560034", "new_address")


def test_a_third_wrong_pincode_goes_to_a_person_and_each_one_is_explained(customer):
    """Jagjot's own chat on 24 December: four wrong pincodes, and the same sentence each time."""
    riya = customer("ADDRESS_ISSUE")
    assert "can't find that pincode. Please check all 6 digits" in riya.say("Flat 12, Test Towers, near City Bank, 56003", "new_address")
    second = riya.say("1234", "new_address")
    assert "can't find that pincode" in second and "shall we send the parcel back?" in second
    assert riya.say("12", "unclear") == "A person from our team will take over from here. They'll write to you in this chat."
    assert riya.did == []


def test_an_address_that_runs_together_is_asked_for_one_part_at_a_time(customer):
    riya = customer("ADDRESS_ISSUE")
    answer = riya.say("flat 12 test towers model road city bank ke paas 560034", "new_address")
    assert "couldn't read that address clearly" in answer and "house number and street" in answer and "Is this" not in answer
    assert "landmark" in riya.say("flat 12 test towers model road", "new_address")
    answer = riya.say("city bank ke paas", "new_address")
    assert "flat 12 test towers model road, city bank, Bengaluru 560034" in answer  # in Hinglish now, like the customer


def test_a_wrong_pincode_in_an_address_that_runs_together_comes_first(customer):
    riya = customer("ADDRESS_ISSUE")
    assert "can't deliver" in riya.say("flat 12 test towers model road city bank ke paas 999999", "new_address")
    assert "house number and street" in riya.say("560034", "new_address")


def test_who_keeps_sending_it_in_one_piece_gets_a_person(customer):
    riya = customer("ADDRESS_ISSUE")
    for _ in range(4):
        riya.say("flat 12 test towers model road city bank ke paas 560034", "new_address")
    assert riya.case()["needs_person"]
