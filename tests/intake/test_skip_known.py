"""Skip what we know: one case per failed delivery."""
from app.intake.open_case import open_case
from app.intake.skip_known import only_new
from app.timeline.one_file import open_file


def test_a_case_we_have_is_skipped_whatever_happened_to_it(tms):
    with open_file() as db:
        case = open_case(db, tms.failures[0])
        for stage in ("new", "offered", "booked"):
            db.execute("UPDATE cases SET stage = ? WHERE id = ?", [stage, case.id])
            assert only_new(db, tms.failures) == []


def test_the_same_parcel_failing_again_is_a_new_case(tms):
    with open_file() as db:
        open_case(db, tms.failures[0])
        again = {**tms.failures[0], "ndr_id": "NDR-AGAIN", "attempt_no": 2}
        assert only_new(db, [tms.failures[0], again]) == [again]


def test_a_judges_chat_does_not_hide_our_own_case_with_the_same_number(tms):
    with open_file() as db:
        open_case(db, tms.failures[0], judge_key="judge-key")
        assert only_new(db, tms.failures) == tms.failures


def test_a_case_from_step_1_is_known_by_its_shipment(tms):
    with open_file() as db:
        open_case(db, tms.failures[0])
        db.execute("UPDATE cases SET ndr_id = NULL")
        assert only_new(db, tms.failures) == []
