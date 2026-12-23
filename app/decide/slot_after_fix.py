"""A fix still needs a slot: the TMS keeps the case open, with no delivery date, after a switch to prepaid.

So this is one fixed path: fix it, then ask for a slot, always. We only send a payment link. We never say it is paid.
"""
from app.foundation.handover_shapes import Step


def step(question, wants, prepaid):
    """`prepaid`: we have already switched this order. None when this message isn't about a fix."""
    if "prepaid" in wants or (question == "pay_online" and "yes" in wants):
        if prepaid:
            return Step(ask="slot", lead="already_prepaid")
        return Step(do="prepaid") if question == "pay_online" else Step(ask="pay_online")
    if question == "address" and wants & {"yes", "no", "new_address", "new_slot"}:
        # TO CONNECT: decide.pincode_first checks and saves the new address here. Until then we don't say it is saved.
        return Step(ask="slot", lead="thanks")
    return None


def already_prepaid(db, case_id):
    return db.execute("SELECT 1 FROM writes WHERE case_id = ? AND action = 'payment-mode' AND state = 'done'",
                      [case_id]).fetchone() is not None
