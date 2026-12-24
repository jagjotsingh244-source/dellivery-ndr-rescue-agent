"""Change of mind: a new wish after a booking is a new decision, so we ask again, and book only after a yes.

The old booking stays until then, and also when they say no. The new one gets a new ticket: with the old ticket, the
TMS says OK and quietly keeps the old slot.
"""
from datetime import date

from app.conversation.read_back import ask, wish_of, words
from app.conversation.suggest_answer import in_words, suggest
from app.decide.pincode_first import FIXING
from app.foundation import india_clock
from app.foundation.handover_shapes import Booking, Step

CHANGES = {"new_slot", "new_address", "prepaid", "return", "never_ordered"}


def booked(case):
    """What the TMS has for this chat, or None."""
    day = case["booked_day"]
    return Booking(awb=case["awb"], day=date.fromisoformat(day), slot=case["booked_slot"]) if day else None


def step(case, question, wants, wish, now):
    """"Already booked", when nothing changes. None when there is no booking, or when they want something new."""
    if booked(case) is None:
        return None
    a_no = wants & {"no", "still_wants"} and question not in FIXING  # a no to an address means "read it again"
    nothing_new = not wants & CHANGES and (case["stage"] == "booked" or "abuse" in wants or a_no)
    same_time = wants & CHANGES == {"new_slot"} and is_booked(case, wish, now)
    return Step(lead="already_booked") if nothing_new or same_time else None


def is_booked(case, wish, now):
    """Is the slot we would offer for this wish the one they already have?"""
    have = booked(case)
    return have is not None and suggest(now, *wish) == (have.day, have.slot)


def keep(db, case, booking):
    """The TMS has this booking. No other question is open now."""
    day = booking.day.isoformat()
    db.execute("UPDATE cases SET stage = 'booked', question = 'slot', offer_day = ?, offer_slot = ?, booked_day = ?, "
               "booked_slot = ?, wish_day = ?, wish_slot = ?, refused = NULL WHERE id = ?",
               [day, booking.slot, day, booking.slot, day, booking.slot, case["id"]])


def already_booked(db, case):
    """Goes back to the booking they have, and says so."""
    have = booked(case)
    keep(db, case, have)
    return words(case, "already_booked", when=in_words(have.day, have.slot, india_clock.now(), case["language"]))


def then_the_slot(db, case):
    """After a fix: the booking they already have, or the slot question, because the TMS has no delivery date yet."""
    if is_booked(case, wish_of(case), india_clock.now()):
        return already_booked(db, case)
    return ask(db, case, "slot", "the parcel has no delivery date yet")


def not_sure(db, case_id):
    """The change got no answer, so the TMS may have the old time or the new one. We don't claim either."""
    db.execute("UPDATE cases SET booked_day = NULL, booked_slot = NULL WHERE id = ?", [case_id])
