"""Suggest an answer: every question offers one allowed slot, so a plain "yes" is enough."""
import re
from datetime import date, timedelta

from app.decide.dates_slots import STARTS, why_not
from app.decide.replies import DAYS, OR, SLOTS
from app.foundation.handover_shapes import REMARKS, Booking

LATER = "later"  # kept next to the times they turned down: they know that we only come within 3 days


# "ok, what days do you come" has an ok in it, but it is a question.
ASKS = re.compile(r"\?|(?<!\S)(?:what|which|when|why|how|who|where|is there|are there|will (?:he|you|they|it|there)|can (?:he|you|they|i)|do you|does|kya|kab|kaun|kaunsa|kaunse"
                  r"|kitn[aei]|kyu|kyun|kyon|kaise|kahan|eppo|eppadi|enna|yaaru|yen|evlo|evvalavu|entha|क्या|कब|कौन|कितन[ाेी]|क्यों|कैसे|कहाँ|कहां"
                  r"|எப்போ|எப்போது|எப்படி|என்ன|யார்|ஏன்|எவ்வளவு|எந்த|எத்தனை)(?=[\s,.!]|$)", re.I)

WHY_NOT = re.compile(r"\b(?:why not|kyu[n]? nahi)\b[?]?|क्यों नहीं", re.I)  # that is a yes


def asks(text):
    return bool(ASKS.search(WHY_NOT.sub("", text)))


def suggest(now, day=None, slot=None, refused=None):
    """The allowed slot nearest to what they named, without a time they turned down. If they named nothing: tomorrow morning."""
    wished = day or now.date() + timedelta(days=1)
    order = list(STARTS)

    def distance(option):
        days = (option[0] - wished).days
        return abs(days), days < 0, abs(order.index(option[1]) - order.index(slot or "morning"))  # a tie: the later day
    return min(left(now, refused) or _allowed(now), key=distance)


def left(now, refused):
    """Every allowed (day, slot) they have not turned down. `refused` is how our file keeps it: "2026-12-26 evening,any morning"."""
    never = set((refused or "").split(","))
    return [(day, slot) for day, slot in _allowed(now) if not {f"{day} {slot}", f"{day} any", f"any {slot}"} & never]


def offered(case):
    return Booking(awb=case["awb"], day=date.fromisoformat(case["offer_day"]), slot=case["offer_slot"])


def agreed(case, facts):
    """A clear yes to exactly the slot we offered. "Yes, but come on Friday" is not, nor "ok, I'll tell you later", and
    neither is naming our own time again: "come Friday night" could also mean that they think we didn't listen."""
    wants, offer = set(facts.wants) - REMARKS, (case["offer_day"], case["offer_slot"])
    named = (facts.day and facts.day.isoformat(), facts.slot)
    waits = {"far_day", "not_sure", "our_rules", "ask_brand"} & set(facts.wants)  # we answer first, and ask again
    turned_down = offer[1] in facts.bad_slots or (facts.bad_day and facts.bad_day.isoformat() == offer[0])
    if "yes" not in wants or waits or turned_down:
        return False
    if wants == {"yes"}:
        return named[0] in (None, offer[0]) and named[1] in (None, offer[1])
    return named == offer and wants <= {"yes", "new_slot", "still_wants"}


def last_day(now, but_not=None):
    return max(day for day, _ in _allowed(now) if day != but_not)


def another(now, near, bad_day=None, bad_slots=()):
    """The allowed (day, slot) nearest to `near` without what doesn't suit them. A later day comes before an earlier one."""
    order = list(STARTS)
    free = [(day, slot) for day, slot in _allowed(now) if day != bad_day and slot not in bad_slots]
    return min(free, default=near, key=lambda option: (option[0] < near[0], abs((option[0] - near[0]).days),
                                                      abs(order.index(option[1]) - order.index(near[1] or "morning"))))


def why_not_theirs(now, day, slot):
    """Why we can't offer the time they named, or None. Without a slot, any free slot on that day is fine."""
    if day is None:
        return None
    problems = [why_not(day, one, now) for one in ([slot] if slot else STARTS)]
    return None if None in problems else problems[-1]


def _allowed(now):
    days = [now.date() + timedelta(days=ahead) for ahead in range(4)]
    return [(day, slot) for day in days for slot in STARTS if why_not(day, slot, now) is None]


def turned_down_times(refused):
    """How many of our own offers they said no to. "Any morning" is no offer: they told us that themselves."""
    return len([one for one in (refused or "").split(",") if " " in one and "any" not in one])


def free_days(now, language, refused=None):
    """Every day we can still come, such as "Friday, Saturday or Monday", so they can see what there is to choose from."""
    *first, last = [DAYS[language][day.weekday()] for day in sorted({day for day, _ in left(now, refused) or _allowed(now)})]
    return f"{', '.join(first)} {OR[language]} {last}" if first else last


def in_words(day, slot, now, language):
    """The day and slot as the customer would say it: "Saturday morning", "kal, Friday subah". Always with the weekday:
    at 1 AM, "tomorrow" alone could be either day."""
    near = {0: "today", 1: "tomorrow"}.get((day - now.date()).days)
    name = DAYS[language][day.weekday()]
    return f"{DAYS[language][near]}, {name} {SLOTS[language][slot]}" if near else f"{name} {SLOTS[language][slot]}"
