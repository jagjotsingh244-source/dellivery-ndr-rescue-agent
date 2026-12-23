"""Suggest an answer: every question offers one allowed slot, so a plain "yes" is enough."""
from datetime import date, timedelta

from app.decide.dates_slots import STARTS, why_not
from app.decide.replies import DAYS, SLOTS
from app.foundation.handover_shapes import Booking


def suggest(now, day=None, slot=None):
    """The allowed slot nearest to what they named. If they named nothing: tomorrow morning."""
    wished = day or now.date() + timedelta(days=1)
    order = list(STARTS)

    def distance(option):
        days = (option[0] - wished).days
        return abs(days), days < 0, abs(order.index(option[1]) - order.index(slot or "morning"))  # a tie: the later day
    return min(_allowed(now), key=distance)


def offered(case):
    return Booking(awb=case["awb"], day=date.fromisoformat(case["offer_day"]), slot=case["offer_slot"])


def agreed(case, facts):
    """A yes to exactly the slot we offered. "Yes, but come on Friday" is not.
    Naming our own day and slot is a yes too: "kal subah aayein?" "kal subah bhejo". Half of it is not enough."""
    named = (facts.day and facts.day.isoformat(), facts.slot)
    if named == (case["offer_day"], case["offer_slot"]):
        return set(facts.wants) <= {"yes", "new_slot", "still_wants"}
    return facts.wants == ("yes",) and named[0] in (None, case["offer_day"]) and named[1] in (None, case["offer_slot"])


def last_day(now, but_not=None):
    return max(day for day, _ in _allowed(now) if day != but_not)


def why_not_theirs(now, day, slot):
    """Why we can't offer the time they named, or None. Without a slot, any free slot on that day is fine."""
    if day is None:
        return None
    problems = [why_not(day, one, now) for one in ([slot] if slot else STARTS)]
    return None if None in problems else problems[-1]


def _allowed(now):
    days = [now.date() + timedelta(days=ahead) for ahead in range(4)]
    return [(day, slot) for day in days for slot in STARTS if why_not(day, slot, now) is None]


def in_words(day, slot, now, language):
    """The day and slot as the customer would say it: "tomorrow morning", "kal subah"."""
    name = {0: "today", 1: "tomorrow"}.get((day - now.date()).days, day.weekday())
    return f"{DAYS[language][name]} {SLOTS[language][slot]}"
