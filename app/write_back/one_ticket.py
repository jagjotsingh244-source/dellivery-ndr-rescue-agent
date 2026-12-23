"""One ticket per decision: the TMS ignores a ticket it already knows, so a retry can't book twice.

Same decision again: same ticket. New decision: new ticket, because the TMS would say OK to the
old one and quietly keep the old slot.
"""
import json
import uuid

from app.foundation import india_clock


def ticket_for(db, case_id, action, body, new=False):
    """Saves the decision with its ticket, in the caller's open file."""
    decision = json.dumps(body, sort_keys=True)
    db.execute("BEGIN IMMEDIATE")  # one at a time, so two taps on Send can't make two tickets
    last = db.execute("SELECT body, ticket FROM writes WHERE case_id = ? AND action = ? ORDER BY id DESC LIMIT 1",
                      [case_id, action]).fetchone()
    if last and last["body"] == decision and not new:
        db.execute("UPDATE writes SET state = 'waiting', reason = NULL WHERE ticket = ? AND state = 'gave_up'",
                   [last["ticket"]])
        return last["ticket"]
    # The new decision takes over, so a restart must not send the old one again.
    db.execute("UPDATE writes SET state = 'gave_up', reason = 'replaced' "
               "WHERE case_id = ? AND action = ? AND state = 'waiting'", [case_id, action])
    ticket = str(uuid.uuid4())
    db.execute("INSERT INTO writes (case_id, action, body, ticket, state, at) VALUES (?, ?, ?, ?, 'waiting', ?)",
               [case_id, action, decision, ticket, india_clock.now().isoformat(timespec="seconds")])
    return ticket
