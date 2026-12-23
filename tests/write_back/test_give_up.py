"""Give up safely: the desk gets the reason, and the case leaves their list once it works."""
from app.timeline.event_log import steps
from app.timeline.one_file import open_file
from app.write_back import right_order
from app.write_back.give_up import needs_a_person


def waiting_for_a_person():
    with open_file() as db:
        return needs_a_person(db)


def test_the_desk_gets_the_case_with_the_reason(tms, jobs):
    tms.down = True
    result = right_order.do("c1", [jobs["morning"]])
    assert (result.done, result.reason) == (False, "no_answer")
    assert waiting_for_a_person() == {"c1": "no_answer"}
    with open_file() as db:
        last = steps(db, "DLV1")[-1]
    assert last["what"].startswith("passed to the desk") and last["why"] == "no_answer"


def test_it_leaves_the_list_once_it_works(tms, jobs):
    tms.down = True
    right_order.do("c1", [jobs["morning"]])
    tms.down = False
    right_order.do("c1", [jobs["evening"]])
    assert waiting_for_a_person() == {}


def test_a_later_stop_does_not_hide_a_failed_booking(tms, jobs):
    tms.down = True
    right_order.do("c1", [jobs["morning"]])
    tms.down = False
    right_order.do("c1", [jobs["stop"]])
    assert waiting_for_a_person() == {"c1": "no_answer"}


def test_once_a_person_has_looked_it_is_off_the_list_until_it_fails_again(tms, jobs):
    from app.write_back.give_up import checked
    tms.down = True
    right_order.do("c1", [jobs["morning"]])
    with open_file() as db:
        checked(db, "c1")
    assert waiting_for_a_person() == {}
    right_order.do("c1", [jobs["morning"]])
    assert waiting_for_a_person() == {"c1": "no_answer"}
