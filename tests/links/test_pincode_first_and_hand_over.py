"""Pincode check + Hand over: wrong twice, so the customer chooses, and the desk can see it."""
from app.conversation import hand_over
from app.timeline.one_file import open_file


def desk():
    with open_file() as db:
        return hand_over.waiting(db)


def test_the_desk_sees_it_after_the_second_wrong_pincode_until_there_is_a_good_one(customer):
    riya = customer("ADDRESS_ISSUE")
    riya.say("Flat 12, Test Towers, near City Bank, 999999", "new_address")
    assert desk() == {}
    assert "another pincode, or shall we send the parcel back" in riya.say("56003", "new_address")
    assert desk() == {riya.id: "the pincode was wrong twice"}
    riya.say("560034", "new_address")
    riya.say("yes", "yes")
    assert desk() == {}


def test_a_person_can_take_over_right_then(customer):
    riya = customer("ADDRESS_ISSUE")
    for _ in range(2):
        riya.say("Flat 12, Test Towers, near City Bank, 999999", "new_address")
    hand_over.take(riya.id, "Asha")
    assert riya.say("560034", "new_address") == "" and riya.did == []
