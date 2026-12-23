"""New test shipment + Open a case: it goes through the normal intake, is known as a test, and the timer doesn't open it twice."""
from app.intake import timer
from app.ops_console import new_test_shipment
from app.timeline.one_file import open_file


def cases():
    with open_file() as db:
        return [dict(row) for row in db.execute("SELECT awb, test, reason, language, stage FROM cases WHERE awb != 'DLV1'")]


def test_it_is_a_normal_case_that_is_marked_as_a_test(tms):
    new_test_shipment.make(new_test_shipment.Choice(language="hinglish", reason="COD_NOT_READY"))
    made, = cases()
    assert (made["test"], made["reason"], made["language"], made["stage"]) == ("1", "COD_NOT_READY", "hinglish", "asked")


def test_the_timer_finds_the_same_parcel_and_leaves_it_alone(tms):
    new_test_shipment.make(new_test_shipment.Choice(language="en", reason="ADDRESS_ISSUE"))
    timer.look()
    assert len(cases()) == 1
