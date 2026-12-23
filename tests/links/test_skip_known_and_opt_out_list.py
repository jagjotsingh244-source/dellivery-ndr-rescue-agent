"""Skip what we know + STOP list: no new case for a customer who said STOP."""
from app.conversation import stages
from app.intake import timer
from app.intake.open_case import open_case
from app.timeline.one_file import open_file


def test_the_timer_opens_no_case_after_a_stop(tms):
    tms.failures[0]["customer"]["phone"] = "0000000001"  # made up
    with open_file() as db:
        case = open_case(db, tms.failures[0]).id
    stages.start(case)
    stages.reply(case, "stop")
    for awb, phone in (("RIYAS_NEXT", "0000000001"), ("SOMEONE_ELSE", "0000000002")):
        tms.add(awb)["customer"]["phone"] = phone
    timer.look()
    with open_file() as db:
        assert [c["awb"] for c in db.execute("SELECT awb FROM cases ORDER BY rowid")] == ["DLV1", "SOMEONE_ELSE"]
