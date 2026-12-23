"""Returns: if they don't want the parcel, ask once, then send it back. Only an answer to that question does it.

"Oh, my brother ordered it" keeps the parcel, whatever was said before. After a return the TMS still says OK to a
new booking, so stages.py answers "not possible any more" to everything that comes later.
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
