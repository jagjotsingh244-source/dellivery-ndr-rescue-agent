"""Give up safely: we couldn't confirm it, so a person has to look, and nobody is told it's booked.

The desk sees the reason. The customer gets the truth, from Conversation.
"""
from app.foundation.handover_shapes import Event
from app.timeline import event_log
from app.write_back.one_ticket import WIPE

CHECKED = "a person checked it: "


def give_up(db, awb, ticket, words, reason):
    db.execute(f"UPDATE writes SET state = 'gave_up', reason = ?, {WIPE} WHERE ticket = ? AND state != 'done'", [reason, ticket])
    event_log.save(db, Event(awb=awb, box="write_back", what=f"passed to the desk: {words}", why=reason))


def needs_a_person(db):
    """{case id: reason}. A case is off the list once a newer try of the same kind has worked, or a
    person has looked."""
    return {row["case_id"]: row["reason"] for row in _open(db)}


def waiting_since(db):
    """{case id: when we first sent what failed}, for the desk's waiting time."""
    first = {}
    for row in _open(db):
        first[row["case_id"]] = min(row["at"], first.get(row["case_id"], row["at"]))
    return first


def _open(db):
    return db.execute("""SELECT case_id, reason, at FROM writes AS w WHERE state = 'gave_up' AND reason NOT LIKE ? AND id =
        (SELECT MAX(id) FROM writes WHERE case_id = w.case_id AND action = w.action)""", [CHECKED + "%"]).fetchall()


def checked(db, case_id):
    """A person has looked at this case. If a later try fails too, it is back on the list."""
    db.execute("UPDATE writes SET reason = ? || reason WHERE case_id = ? AND state = 'gave_up' AND reason NOT LIKE ?",
               [CHECKED, case_id, CHECKED + "%"])
