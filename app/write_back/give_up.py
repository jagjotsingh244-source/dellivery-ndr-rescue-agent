"""Give up safely: we couldn't confirm it, so a person has to look, and nobody is told it's booked.

The desk sees the reason. The customer gets the truth, from Conversation.
"""
from app.foundation.handover_shapes import Event
from app.timeline import event_log


def give_up(db, awb, ticket, words, reason):
    db.execute("UPDATE writes SET state = 'gave_up', reason = ? WHERE ticket = ? AND state != 'done'", [reason, ticket])
    event_log.save(db, Event(awb=awb, box="write_back", what=f"passed to the desk: {words}", why=reason))


def needs_a_person(db):
    """{case id: reason}. A case is off the list once a newer try of the same kind has worked."""
    return dict(db.execute("""SELECT case_id, reason FROM writes AS w WHERE state = 'gave_up' AND id =
        (SELECT MAX(id) FROM writes WHERE case_id = w.case_id AND action = w.action)""").fetchall())
