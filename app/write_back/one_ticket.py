"""One ticket per decision: the TMS ignores a ticket it already knows, so a retry can't book twice.

Same decision again: same ticket. New decision: new ticket, because the TMS would say OK to the
old one and quietly keep the old slot.
"""
import uuid

from app.foundation import india_clock
from app.foundation.handover_shapes import Event
from app.foundation.keys_and_switches import read_settings
from app.timeline import event_log
from app.timeline.one_file import open_file
from app.tms_client.retry import call
from app.tms_client.right_key import key_for


def book(case_id, booking):
    """Returns only when the TMS has answered yes. Any error means: not sure, so try again."""
    slot = f"{booking.day} {booking.slot}"
    with open_file() as db:
        ticket = _ticket_for(db, case_id, booking)  # saved before anything is sent
        key = key_for(db, case_id, read_settings().tms_key)
        event_log.save(db, Event(awb=booking.awb, box="write_back", what=f"sending {slot}", why=f"ticket {ticket}"))

    call(key, "POST", f"/v1/shipments/{booking.awb}/reattempt",
         {"date": booking.day.isoformat(), "slot": booking.slot}, ticket)

    with open_file() as db:
        event_log.save(db, Event(awb=booking.awb, box="write_back", what=f"booked {slot}", why="the TMS said yes"))


def _ticket_for(db, case_id, booking):
    decision = (booking.day.isoformat(), booking.slot)
    db.execute("BEGIN IMMEDIATE")  # one at a time, so two taps on Send can't make two tickets
    last = db.execute("SELECT day, slot, ticket FROM tickets WHERE case_id = ? ORDER BY id DESC LIMIT 1",
                      [case_id]).fetchone()
    if last and (last["day"], last["slot"]) == decision:
        return last["ticket"]
    ticket = str(uuid.uuid4())
    db.execute("INSERT INTO tickets (case_id, day, slot, ticket, at) VALUES (?, ?, ?, ?, ?)",
               [case_id, *decision, ticket, india_clock.now().isoformat(timespec="seconds")])
    return ticket
