"""Two requests in one message: "I'll pay online, bring it tomorrow evening" is two jobs, and we do both.

The order is fixed: a return, then the address, then the payment, then the slot. The time they name is saved at once,
so we still offer it after the other question. That way one job can't make us forget the other.
"""
from datetime import date

from app.conversation import change_of_mind, stay_polite
from app.conversation.read_back import wish_of
from app.conversation.suggest_answer import LATER, agreed, another, last_day, offered, why_not_theirs
from app.decide import allowed_actions, no_promises, pincode_first, returns, slot_after_fix
from app.decide.dates_slots import why_not
from app.decide.pincode_first import FIXING, Draft
from app.foundation.handover_shapes import REMARKS, Booking, Step


def remarks(case, facts, question, draft, prepaid, now):
    """What they say besides a request, such as "nobody called me" or "what time?": (the facts without it, the question
    this answers, the names of our sentences). Only the sentences are new. What we do still comes from the rules below."""
    wants, day, said = set(facts.wants), facts.day, set(facts.wants) & REMARKS
    wants, names = wants - said, []
    if "complaint" in said and "abuse" not in wants:
        names.append("sorry_for_that")
    if "keep_cash" in said and "prepaid" not in wants:
        names.append("no_cash_now" if prepaid else "cash_ok" if case["reason"] == "COD_NOT_READY" else "payment_same")
        if question == "pay_online":
            wants = wants - {"yes"} | {"no"}
        elif question in ("slot", "want_it", "return"):  # the no is about the payment, and they do want the parcel
            wants = wants - {"no"} | ({"still_wants"} if question != "slot" and not wants & returns.SENT_BACK else set())
    if "how_to_pay" in said and "prepaid" not in wants and "keep_cash" not in said and case["reason"] == "COD_NOT_READY" and not prepaid:
        names.append("pay_by_link")
    if "special_wish" in said:
        names.append("cannot_promise")
    why_not_that_day = "far_day" in said or ("new_slot" in wants and why_not_theirs(now, day, facts.slot))
    night, rules = "night" in said and "what_time" not in said, "our_rules" in said  # "9 pm?" gets the answer about the hour
    if why_not_theirs(now, day, None) == "sunday" and night and (rules or "new_slot" in wants):
        names.append("no_sunday_night")
    elif why_not_theirs(now, day, None) == "sunday" and rules and "new_slot" not in wants:  # "you don't come on Sunday?"
        names.append("slot_sunday")
    elif not why_not_that_day and (night or rules):  # otherwise the reason has the rule in it already
        names.append("no_night" if night else "our_rules")
    elif "change_later" in said:
        names.append("change_later")
    if "ask_brand" in said and "discount" not in wants:
        names.append("ask_brand")
    if said & {"our_rules", "ask_brand"}:  # "yes, but is there a charge?" is not a yes yet. We answer, and ask again
        wants = wants - {"yes"}
    if "address_ok" in said and "new_address" not in wants and not draft.new:  # an address that our code found always wins
        if question == "confirm_address":
            wants = wants - {"no"} | {"yes"}
        else:
            names.append("keep_address")
            if question in FIXING | {"address"}:
                question, wants = "address", wants - {"yes"} | {"no"}
    if "far_day" in said and day is None:
        names.append("slot_too_far")
        day, wants = last_day(now), wants | {"new_slot"}
    if "not_sure" in said and not wants - {"yes", "no", "still_wants", "unclear"}:
        names.append("take_your_time")
        wants = wants - {"yes", "no"}  # "not now, I'll tell you" is no no to the parcel, and "ok, later" is no yes
    if question == "slot" and wants & {"yes", "no"} and (facts.bad_day or facts.bad_slots):
        wants = wants - {"yes", "no"} | {"new_slot"}
    if said == {"thanks"} and not wants:
        names.append("welcome")
    return facts.model_copy(update={"wants": tuple(sorted(wants)), "day": day}), question, names


def repeats(case, facts):
    """They name the time we have just offered them, for the second time, and still no yes: they think we didn't listen."""
    named, wish = (facts.day, facts.slot), wish_of(case)
    offer = case["offer_day"] and date.fromisoformat(case["offer_day"]), case["offer_slot"]
    return (set(facts.wants) <= {"new_slot", "still_wants"} and named != (None, None) and named == wish
            and all(half in (None, ours) for half, ours in zip(named, offer)))


def read(case, facts, question, seen, draft, prepaid, now):
    """Everything in one message: (the next step, the time they want so far, what is not allowed, our no to money).
    `question` is the one this message answers."""
    have = change_of_mind.booked(case)
    no_money, wants = no_promises.answer(facts.wants, case["language"])
    wants, refused = allowed_actions.split(wants, case["brand"])
    if "yes" in wants and (facts.day or facts.slot) and question != "return":
        wants = wants | {"new_slot"}  # "yes, but on Friday"
    if "what_parcel" in wants:  # "yes, but what is in it?" is not a yes yet. We answer, and ask again
        wants = wants - {"what_parcel", "yes"}
    wants = wants if seen else wants - {"yes", "no"}  # nobody can say yes to a question they haven't seen
    wish = (have.day, have.slot) if case["stage"] == "booked" else wish_of(case)
    if "new_slot" in wants or (question == "slot" and "no" in wants):
        offer = case["offer_day"] and date.fromisoformat(case["offer_day"]), case["offer_slot"]
        wish = new_wish(wish, wants, facts.day, facts.slot, now, have and have.day, offer, facts.bad_day, facts.bad_slots)
    step = change_of_mind.step(case, question, wants, wish, now) or next_step(
        question, wants, seen, upset=case["stage"] in ("upset", "closed"), prepaid=prepaid,
        no_later=case["offer_day"] == last_day(now).isoformat(), draft=draft)
    return step, wish, refused, no_money


def next_step(question, wants, seen=True, upset=False, prepaid=False, no_later=False, draft=Draft()):
    """The first thing to do or ask. `seen`: they had already seen our open question when they wrote this."""
    answered = question if seen else None
    wants = wants if seen else wants - {"yes", "no"}
    return (stay_polite.step(question, wants, upset) or returns.step(answered, wants)
            or pincode_first.step(answered, wants, draft) or slot_after_fix.step(answered, wants, prepaid)
            or _slot(question, answered, wants, no_later))


def _slot(question, answered, wants, no_later):
    if wants & {"new_slot", "still_wants"} or (answered in ("pay_online", "want_it", "return") and wants & {"yes", "no"}):
        return Step(ask="slot", lead="thanks")
    if answered == "slot" and "no" in wants:  # no to our time. When we have no later one, maybe they don't want it
        return Step(ask="want_it") if no_later else Step(ask="slot", lead="other_time")
    return Step(ask=question, lead="not_understood" if answered else None)


def new_wish(wish, wants, day, slot, now, booked_day=None, offer=(None, None), bad_day=None, bad_slots=()):
    """The (day, slot) they want so far. A new half replaces the old half. "Another time" means the last day we have,
    but never the day they already have. `offer` is what we had offered. A time that is bad for them never comes back."""
    day, slot = None if day == bad_day else day, None if slot in bad_slots else slot
    if (bad_day and not day) or (bad_slots and not slot):
        near = (day or wish[0] or offer[0] or last_day(now), slot or wish[1] or offer[1])
        best = another(now, near, bad_day, bad_slots)
        return best[0], best[1] if bad_slots else slot or wish[1]
    if not (day or slot) and wants & {"new_slot", "no"}:
        day = last_day(now, but_not=booked_day)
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


def turned_down(case, facts, wants, question, now):
    """The times that don't suit them, the way our file keeps them. We never offer one of these again, unless they name
    it themselves. `wants` and `question` are what is left after remarks(), and None when they had not seen our question."""
    never, named = set(filter(None, (case["refused"] or "").split(","))), (facts.day, facts.slot)
    on = facts.bad_day or (facts.day if facts.day and facts.bad_slots else None)
    never |= {f"{on or 'any'} {slot}" for slot in facts.bad_slots} or ({f"{on} any"} if on else set())
    asks_for_another = "new_slot" in wants and named == (None, None)
    if question == "slot" and case["offer_day"] and ("no" in wants or asks_for_another) and not (facts.bad_day or facts.bad_slots):
        never.add(f"{case['offer_day']} {case['offer_slot']}")
    if "new_slot" in wants or "yes" in wants:
        if facts.day and facts.slot:
            never -= {f"{facts.day} {facts.slot}", f"{facts.day} any", f"any {facts.slot}"}
        elif facts.day:
            never -= {f"{facts.day} any"}
        elif facts.slot:
            never -= {f"any {facts.slot}"}
    if why_not_theirs(now, *named) == "too_far":
        never.add(LATER)
    return ",".join(sorted(never)) or None


def save_wish(db, case_id, wish):
    db.execute("UPDATE cases SET wish_day = ?, wish_slot = ? WHERE id = ?", [wish[0] and wish[0].isoformat(), wish[1], case_id])
