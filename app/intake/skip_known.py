"""Skip what we know: one case per failed delivery, so nobody gets the same first message twice.

The same parcel can fail again later. The TMS gives that a new number, so it gets a new case.
A customer on the STOP list gets no new case at all.
"""
from app.timeline import opt_out_list


def only_new(db, found):
    # A judge's chat uses the judge's own TMS, where the same numbers can mean other parcels.
    ours = db.execute("SELECT ndr_id, awb FROM cases WHERE id NOT IN (SELECT case_id FROM judge_keys)").fetchall()
    known = {case["ndr_id"] for case in ours}
    opened_in_step_1 = {case["awb"] for case in ours if case["ndr_id"] is None}  # we didn't save the number yet
    return [failed for failed in found if failed["ndr_id"] not in known and failed["awb"] not in opened_in_step_1
            and not opt_out_list.has(db, opt_out_list.label(failed))]
