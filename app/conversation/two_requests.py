"""Two requests in one message: "I'll pay online, bring it tomorrow evening" is two jobs, and we do both.

The order is fixed: a return, then the payment, then the slot. The time they name is saved at once, so we still
offer it after the other question. That way one job can't make us forget the other.
"""
from datetime import date

from app.conversation import stay_polite
from app.conversation.suggest_answer import agreed, last_day, offered
from app.decide import allowed_actions, no_promises, returns, slot_after_fix
from app.decide.dates_slots import why_not
from app.foundation.handover_shapes import Booking, Step


def read(case, question, facts, seen, prepaid, now):
    """Everything in one message: (the next step, the time they want so far, what is not allowed, our no to money)."""
    no_money, wants = no_promises.answer(facts.wants, case["language"])
    wants, refused = allowed_actions.split(wants, case["brand"])
    if "yes" in wants and (facts.day or facts.slot) and question != "return":
        wants = wants | {"new_slot"}  # "yes, but on Friday"
    wish = wish_of(case)
    if "new_slot" in wants or (seen and question == "slot" and "no" in wants):
        wish = new_wish(wish, wants, facts.day, facts.slot, now)
    step = next_step(question, wants, seen, upset=case["stage"] in ("upset", "closed"), prepaid=prepaid,
                     no_later=case["offer_day"] == last_day(now).isoformat())
    return step, wish, refused, no_money


def next_step(question, wants, seen=True, upset=False, prepaid=False, no_later=False):
    """The first thing to do or ask. `seen`: they had already seen our open question when they wrote this."""
    answered = question if seen else None  # nobody can say yes to a question they haven't seen
    wants = wants if seen else wants - {"yes", "no"}
    return (stay_polite.step(question, wants, upset) or returns.step(answered, wants)
            or slot_after_fix.step(answered, wants, prepaid) or _slot(question, answered, wants, no_later))


def _slot(question, answered, wants, no_later):
    if wants & {"new_slot", "still_wants"} or (answered not in (None, "slot", "address") and wants & {"yes", "no"}):
        return Step(ask="slot", lead="thanks")
    if answered == "slot" and "no" in wants:  # no to our time. When we have no later one, maybe they don't want it
        return Step(ask="want_it") if no_later else Step(ask="slot", lead="other_time")
    return Step(ask=question, lead="not_understood" if answered else None)


def new_wish(wish, wants, day, slot, now):
    """The (day, slot) they want so far. A new half replaces the old half. "Another time" means the last day we have."""
    if not (day or slot) and wants & {"new_slot", "no"}:
        day = last_day(now)
    return day or wish[0], slot or wish[1]


def booking_before_stop(case, facts, now):
    """"Come tomorrow evening, then stop messaging me." We can't ask anything back, so only a clear slot is booked."""
    rest = facts.model_copy(update={"wants": tuple(want for want in facts.wants if want != "stop")})
    if "new_slot" in rest.wants and facts.day and facts.slot:
        booking = Booking(awb=case["awb"], day=facts.day, slot=facts.slot)
    elif case["question"] in (None, "slot") and case["offer_day"] and agreed(case, rest):
        booking = offered(case)
    else:
        return None
    too_late = case["stage"] in ("booked", "returned") or why_not(booking.day, booking.slot, now)
    return None if too_late else booking


def wish_of(case):
    """The (day, slot) they named, with None for a part they didn't. It is in our file, so a restart keeps it."""
    return case["wish_day"] and date.fromisoformat(case["wish_day"]), case["wish_slot"]


def save_wish(db, case_id, wish):
    db.execute("UPDATE cases SET wish_day = ?, wish_slot = ? WHERE id = ?", [wish[0] and wish[0].isoformat(), wish[1], case_id])
