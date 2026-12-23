"""Stay on track, or close politely: anger gets no argument, writes nothing, and never sends a parcel back.

The first time we ask one simple question. If only insults come back, we say goodbye and stop asking. A message with
a real request in it is never handled here, however angry it is.
"""
from app.foundation.handover_shapes import Step

NO_REQUEST = {"unclear", "off_topic", "no"}


def step(question, wants, upset):
    """`upset`: their last message was only insults too. None when there is a real request in the message."""
    if "abuse" in wants and wants <= {"abuse", *NO_REQUEST}:
        return Step(lead="goodbye") if upset else Step(ask="want_it", lead="upset")
    if "off_topic" in wants and wants <= {"off_topic", "unclear"}:
        return Step(ask=question, lead="off_topic")
    return None
