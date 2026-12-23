"""Give up safely + Hand over: what we couldn't confirm is on the desk's one list, until it works or a person has looked."""
from app.conversation import hand_over
from app.timeline.one_file import open_file


def desk():
    with open_file() as db:
        return hand_over.waiting(db)


def test_a_booking_that_failed_is_on_the_list_until_it_works(customer, tms):
    riya = customer()
    tms.down = True
    riya.say("yes", "yes")
    assert desk() == {riya.id: "no_answer"}
    tms.down = False
    riya.say("yes", "yes")
    assert desk() == {}


def test_a_person_who_gives_it_back_has_looked_at_it(customer, tms):
    riya = customer()
    tms.down = True
    riya.say("yes", "yes")
    hand_over.take(riya.id, "Asha")
    assert desk() == {riya.id: "no_answer"}  # still on it while they work
    hand_over.hand_back(riya.id)
    assert desk() == {}
    riya.say("yes", "yes")
    assert desk() == {riya.id: "no_answer"}  # it failed again
