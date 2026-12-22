"""Chat stages: which question the chat is on, and which slot we offered.

Both are saved in the file, so after a restart a "yes" still means the slot we asked about.
The stages: new -> offered -> booked
"""
from datetime import date

from app.conversation.suggest_answer import in_words, suggest
from app.decide.dates_slots import why_not
from app.foundation import india_clock
from app.foundation.handover_shapes import Booking, Event
from app.timeline import event_log
from app.timeline.one_file import open_file
from app.understand import stand_in as understand
from app.write_back import one_ticket


def start(case_id):
    """The first message."""
    with open_file() as db:
        case = _find(db, case_id)
        return _offer(db, case, f"Hi! We couldn't deliver your {case['brand']} order. ", "first message")


def reply(case_id, text, book=one_ticket.book):
    """One message in, the replies out. `book` is Write-back: it returns only when the TMS has the booking."""
    now = india_clock.now()
    with open_file() as db:
        case = _find(db, case_id)
        _say(db, case_id, "customer", text)
        facts = understand.read(text)
        _step(db, case, "understand", f"read as {facts.want}", "stand-in: knows only the word yes")
        if case["stage"] == "booked":
            return _answer(db, case_id, f"Your delivery is already booked for {case['offer_day']}, {case['offer_slot']}.")
        if facts.want != "yes":
            return _offer(db, case, "Sorry, I didn't get that. ", "answer not clear")
        booking = Booking(awb=case["awb"], day=date.fromisoformat(case["offer_day"]), slot=case["offer_slot"])
        problem = why_not(booking.day, booking.slot, now)
        if problem:
            _step(db, case, "decide", "slot refused", problem)
            return _offer(db, case, "Sorry, that time is no longer available. ", problem)
        _step(db, case, "decide", "slot allowed", "within 3 days, not a Sunday, not passed")

    book(case_id, booking)  # if this fails, the stage has not moved, so the next "yes" tries again

    with open_file() as db:
        db.execute("UPDATE cases SET stage = 'booked' WHERE id = ?", [case_id])
        _step(db, case, "conversation", "told the customer it is booked", "the TMS has the booking")
        return _answer(db, case_id, f"Done! Your delivery is booked for {in_words(booking.day, booking.slot, now)}.")


def _offer(db, case, opening, why):
    now = india_clock.now()
    day, slot = suggest(now)
    db.execute("UPDATE cases SET stage = 'offered', offer_day = ?, offer_slot = ? WHERE id = ?",
               [day.isoformat(), slot, case["id"]])
    _step(db, case, "conversation", f"offered {day} {slot}", why)
    return _answer(db, case["id"], f"{opening}Shall we come {in_words(day, slot, now)}? Reply yes to confirm.")


def _find(db, case_id):
    case = db.execute("SELECT * FROM cases WHERE id = ?", [case_id]).fetchone()
    if case is None:
        raise LookupError("no such chat")
    return case


def _answer(db, case_id, text):
    _say(db, case_id, "agent", text)
    return [text]


def _say(db, case_id, who, text):
    db.execute("INSERT INTO messages (case_id, who, text, at) VALUES (?, ?, ?, ?)",
               [case_id, who, text, india_clock.now().isoformat(timespec="seconds")])


def _step(db, case, box, what, why):
    event_log.save(db, Event(awb=case["awb"], box=box, what=what, why=why))
