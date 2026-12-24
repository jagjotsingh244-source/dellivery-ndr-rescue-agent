"""Read back, then write: every question repeats what we are about to do, and only a yes to it goes to the TMS.

The AI can misread a message, and the TMS says OK to almost anything and can't undo it. So job_for() is the one place
that turns the open question into something to send. Only a STOP needs no question.
A new address is private: our records say "[address]", and only the customer's own screen shows the real words.
"""
from datetime import date

from app.conversation.suggest_answer import free_days, in_words, offered, suggest, why_not_theirs
from app.decide import allowed_actions, pincode_first, returns
from app.decide.replies import FOR_TIME, say
from app.foundation import india_clock
from app.foundation.brand_settings import for_brand
from app.foundation.handover_shapes import Address, Event, Prepaid, Return
from app.timeline import event_log

COVER = "[address]"


def find(db, case_id):
    case = db.execute("SELECT * FROM cases WHERE id = ?", [case_id]).fetchone()
    if case is None:
        raise LookupError("no such chat")
    case = {**case, "language": for_brand(case["brand"]).language_for(case["language"])}
    if case["stage"] != "new" and returns.sent_back(db, case):
        case["stage"] = "returned"
    return case


def words(case, name, **blanks):
    """A ready-made sentence in the customer's language and the brand's tone."""
    blanks = {"brand": case["brand"], "days": free_days(india_clock.now(), case["language"], case["refused"]), **blanks}
    return say(name, case["language"], for_brand(case["brand"]).tone, **blanks)


def question_of(case):
    """The open question, or None after a booking. Chats from before step 4 have none saved: they were about a slot."""
    return None if case["stage"] == "booked" else case["question"] or "slot"


def job_for(case):
    """What a yes to the open question sends to the TMS. None if it sends nothing."""
    question = question_of(case)
    if question == "slot" and case["offer_day"]:
        return offered(case)
    if question == "confirm_address":
        return Address(awb=case["awb"], **pincode_first.address(case["id"]))
    kind = {"pay_online": Prepaid, "return": Return}.get(question)
    return kind and kind(awb=case["awb"])


def label(case, question):
    """How the timeline calls this question. For a slot it has the time in it, so another time is another question."""
    if question != "slot":
        return f"asked the {question} question"
    day, slot = suggest(india_clock.now(), *wish_of(case), case["refused"])
    return f"offered {day} {slot}"


def ask(db, case, question, why, short=False, explained=False):
    """Saves which question is open now, so a yes can only answer that one. Gives back the words to ask it.
    `short`: without "reply yes to confirm", for somebody who has read that already. `explained`: they know why we can't
    come at the time they named."""
    question, sorry = allowed_actions.may_ask(question, case["brand"]), None
    if question == "confirm_address" and pincode_first.address(case["id"]) is None:  # a restart lost it
        question, sorry = "house", "address_lost"
    if question != "slot":
        db.execute("UPDATE cases SET stage = 'asked', question = ? WHERE id = ?", [question, case["id"]])
        step(db, case, label(case, question), why)
        return " ".join(words(case, name) for name in (sorry, "ask_" + question) if name)
    now = india_clock.now()
    day, slot = suggest(now, *wish_of(case), case["refused"])
    problem = None if explained else why_not_theirs(now, *wish_of(case))  # why it isn't the time they named
    db.execute("UPDATE cases SET stage = 'offered', question = 'slot', offer_day = ?, offer_slot = ? WHERE id = ?",
               [day.isoformat(), slot, case["id"]])
    step(db, case, label(case, "slot"), why)
    question = words(case, "ask_slot_again" if short else "ask_slot", when=in_words(day, slot, now, case["language"]))
    return f"{words(case, FOR_TIME[problem])} {question}" if problem else question


def knows_how(db, case):
    """Have they read "reply yes to confirm, or tell us a better time" in this chat already?"""
    how = words(case, "ask_slot", when="|").rpartition("|")[2]
    return any(how in row["text"] for row in db.execute("SELECT text FROM messages WHERE case_id = ? AND who = 'agent'", [case["id"]]))


def last_said(case):
    """What the customer is looking at, for the AI: in English, and without the STOP line, so it can't mix those up."""
    if case["stage"] == "returned":
        return say("already_returned", "en")
    if case["stage"] != "booked" and question_of(case) != "slot":
        return say("ask_" + question_of(case), "en")
    if not case["offer_day"]:
        return ""
    when = in_words(date.fromisoformat(case["offer_day"]), case["offer_slot"], india_clock.now(), "en")
    return say("already_booked" if case["stage"] == "booked" else "ask_slot", "en", when=when)


def for_customer(case_id, text):
    """The same message with their own new address in it, as long as it waits for their yes."""
    new = pincode_first.address(case_id)
    return text.replace(COVER, "{line1}, {landmark}, {city} {pincode}".format(**new)) if new else text


def wish_of(case):
    """The (day, slot) they named, with None for a part they didn't. It is in our file, so a restart keeps it."""
    return case["wish_day"] and date.fromisoformat(case["wish_day"]), case["wish_slot"]


def step(db, case, what, why, box="conversation"):
    event_log.save(db, Event(awb=case["awb"], box=box, what=what, why=why))
