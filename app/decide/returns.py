"""Returns: if they don't want the parcel, ask once, then send it back. Only an answer to that question does it.

"Oh, my brother ordered it" keeps the parcel, whatever was said before. After a return the TMS still says OK to a
new booking, so we answer "not possible any more" to everything that comes later, in every chat about this shipment.
"""
from app.foundation.handover_shapes import Step

SENT_BACK = {"return", "never_ordered"}
KEEPS_IT = {"still_wants", "new_slot", "new_address", "prepaid"}


def step(question, wants):
    """`question` is the open one. None when this message isn't about sending the parcel back."""
    if wants & KEEPS_IT:
        return None
    if question == "return" and wants & {"yes", *SENT_BACK}:
        return Step(do="return")
    if wants & SENT_BACK or (question == "want_it" and "no" in wants):
        return Step(ask="return")
    return None


def sent_back(db, case):
    """Is this shipment going back already, also when that happened in another chat? The TMS would still say OK to a
    booking. A judge's chat uses the judge's own TMS, where the same number can mean another parcel."""
    return db.execute("""SELECT 1 FROM writes JOIN cases ON cases.id = writes.case_id
        LEFT JOIN judge_keys AS theirs ON theirs.case_id = cases.id LEFT JOIN judge_keys AS ours ON ours.case_id = ?
        WHERE awb = ? AND action = 'rto' AND state = 'done' AND theirs.tms_key IS ours.tms_key""",
                      [case["id"], case["awb"]]).fetchone() is not None
