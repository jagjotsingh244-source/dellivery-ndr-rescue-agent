"""Chat stages: which question the chat is on, and which slot we offered.

Both are saved in the file, so after a restart a "yes" still means the question we asked.
The stages: new -> asked -> offered (a slot) -> booked. After a STOP: stopped, and we never write again.
"""
import logging
from datetime import date

from app.conversation import opening
from app.conversation.suggest_answer import in_words, suggest
from app.decide import allowed_actions, no_promises
from app.decide.dates_slots import why_not
from app.decide.replies import for_no, say
from app.foundation import india_clock
from app.foundation.brand_settings import for_brand
from app.foundation.handover_shapes import Booking, Event, Result, Stop
from app.timeline import event_log, mask_saved, opt_out_list
from app.timeline.one_file import open_file
from app.understand import ask_ai as understand
from app.understand.language import spot
from app.understand.stop_check import is_stop
from app.write_back import right_order, save_first

# The answers that settle a question, so we go on to the slot. A "new_slot" names a time, so they want the parcel.
SETTLES = {"address": {"yes", "no", "new_address", "new_slot"}, "pay_online": {"yes", "no", "prepaid", "new_slot"},
           "want_it": {"yes", "still_wants", "new_slot"}}


def start(case_id):
    """The first message. It goes out once, even if two parts of the agent start the same chat."""
    with open_file() as db:
        db.execute("BEGIN IMMEDIATE")
        case = _find(db, case_id)
        if case["stage"] != "new":
            return [m["text"] for m in db.execute("SELECT text FROM messages WHERE case_id = ? ORDER BY id LIMIT 1",
                                                  [case_id])]
        if opt_out_list.stopped(db, case_id):
            return _stay_silent(db, case)
        db.execute("UPDATE cases SET started_at = ? WHERE id = ?", [india_clock.now().isoformat(), case_id])
        question = allowed_actions.may_ask(opening.first_question(case["reason"]), case["brand"])
        question = _open_question(db, case, question, "first message")
        return _answer(db, case_id, opening.message(case["reason"], case["language"], case["brand"], question))


def reply(case_id, text, do=right_order.do):
    """One message in, the replies out. `do` is Write-back: it returns when the TMS has it, or it has given up."""
    if is_stop(text):  # before anything else, so it works even when the AI is down
        return _stop(case_id, text, do)
    text = mask_saved.mask(case_id, text)  # from here on, nobody sees the private parts
    with open_file() as db:
        case = _find(db, case_id)
        _say(db, case_id, "customer", text)
        if opt_out_list.stopped(db, case_id):
            return _stay_silent(db, case)
        language = for_brand(case["brand"]).language_for(spot(text, case["language"]))
        if language != case["language"]:
            db.execute("UPDATE cases SET language = ? WHERE id = ?", [language, case_id])
            _step(db, case, "understand", f"language is now {language}", f"it was {case['language']}")
    # The AI takes a second or two. Our file is closed meanwhile, so other chats don't have to wait.
    asked = _last_said(case, "en")
    facts, how = understand.read(case_id, text, asked)
    with open_file() as db:
        case = _find(db, case_id)
        if opt_out_list.stopped(db, case_id):  # they said STOP while the AI was reading
            return _stay_silent(db, case)
        if facts is None:  # it could be a STOP in other words, so we write nothing
            _step(db, case, "conversation", "a person has to read this message", how)
            return []
        _step(db, case, "understand", f"read as {', '.join(facts.wants)}", how)
        if "stop" in facts.wants:
            booking = _booking_before_stop(case, facts)
            _never_again(db, case)
            jobs = [booking, Stop(awb=case["awb"])] if booking else [Stop(awb=case["awb"])]
        elif case["stage"] == "booked":
            no_money, _ = no_promises.answer(facts.wants, case["language"])
            return _answer(db, case_id, no_money, _last_said(case, case["language"]))
        elif not _agreed(case, facts) or asked != _last_said(case, "en"):  # or a second tap, meant for the question before
            return _go_on(db, case, facts)
        else:
            booking = _offered(case)
            problem = why_not(booking.day, booking.slot, india_clock.now())
            if problem:
                _step(db, case, "decide", "slot refused", problem)
                return _answer(db, case_id, _words(case, "slot_gone"), _open_question(db, case, "slot", problem))
            _step(db, case, "decide", "slot allowed", "within 3 days, not a Sunday, not passed")
            jobs = [booking]
    result = do(case_id, jobs)
    return [] if "stop" in facts.wants else _tell(case, booking, result)


def _offered(case):
    return Booking(awb=case["awb"], day=date.fromisoformat(case["offer_day"]), slot=case["offer_slot"])


def _question(case):
    """The question that is open. Chats from before step 4 have none saved, and they were all asked about a slot."""
    return case["question"] or "slot"


def _last_said(case, language):
    """What a "yes" would answer. For the AI in English, and without the STOP line, so it can't mix those two up."""
    if case["stage"] != "booked" and _question(case) != "slot":
        return say("ask_" + _question(case), language)
    if not case["offer_day"]:
        return ""
    when = in_words(date.fromisoformat(case["offer_day"]), case["offer_slot"], india_clock.now(), language)
    return say("already_booked" if case["stage"] == "booked" else "ask_slot", language, when=when)


def _go_on(db, case, facts):
    """Not a yes to our slot. Either it settles another question, and we go on to the slot, or we ask the same again."""
    no_money, wants = no_promises.answer(facts.wants, case["language"])
    wants, refused = allowed_actions.split(wants, case["brand"])
    if refused:
        _step(db, case, "decide", f"not allowed: {', '.join(sorted(refused))}", "it is not on the brand's list")
    sorry = " ".join(filter(None, [no_money, refused and _words(case, "not_possible")]))
    question = _question(case)
    if question != "slot" and wants & SETTLES[question]:
        # TO CONNECT, nothing is sent to the TMS yet: a new address -> decide.pincode_first,
        # paying online -> decide.slot_after_fix. Until then we say neither is done.
        before, why = sorry or _words(case, "thanks"), f"the {question} question is answered"
        question = "slot"
    else:
        before, why = sorry or _words(case, "not_understood"), "no clear answer to our question"
    return _answer(db, case["id"], before, _open_question(db, case, question, why))


def _agreed(case, facts):
    """A yes to exactly our slot. "Yes, but come on Friday" is not, and neither is a yes to another question."""
    return (_question(case) == "slot" and facts.wants == ("yes",) and facts.slot in (None, case["offer_slot"])
            and (facts.day is None or facts.day.isoformat() == case["offer_day"]))


def _booking_before_stop(case, facts):
    """"Come tomorrow evening, then stop messaging me." We can't ask anything back, so only a clear slot is booked."""
    if "new_slot" in facts.wants and facts.day and facts.slot:
        booking = Booking(awb=case["awb"], day=facts.day, slot=facts.slot)
    elif _agreed(case, facts.model_copy(update={"wants": tuple(w for w in facts.wants if w != "stop")})):
        booking = _offered(case)
    else:
        return None
    too_late = case["stage"] == "booked" or why_not(booking.day, booking.slot, india_clock.now())
    return None if too_late else booking


def _stop(case_id, text, do):
    """First our own list, so we are silent from now on. Then the TMS."""
    with open_file() as db:
        case = _find(db, case_id)
        _say(db, case_id, "customer", text)
        if opt_out_list.stopped(db, case_id):
            return _stay_silent(db, case)
        _step(db, case, "understand", "read as stop", "the whole message is a stop word")
        _never_again(db, case)
    do(case_id, [Stop(awb=case["awb"])])
    return []


def _never_again(db, case):
    """On our own list, so we are silent from now on, whatever the TMS does."""
    opt_out_list.add(db, case["id"])
    db.execute("UPDATE cases SET stage = 'stopped' WHERE id = ?", [case["id"]])


def _stay_silent(db, case):
    db.execute("UPDATE cases SET stage = 'stopped' WHERE id = ?", [case["id"]])
    _step(db, case, "conversation", "sent nothing", "the customer said STOP")
    return []


def after_restart(unfinished, do=right_order.do):
    """Finishes what a restart interrupted, and tells the customer how it ended."""
    for case_id, jobs in unfinished.items():
        try:
            with open_file() as db:
                case = _find(db, case_id)
            booking = next((job for job in jobs if isinstance(job, Booking)), None)
            if booking and why_not(booking.day, booking.slot, india_clock.now()):
                # Too late to send it again, and we can't tell if it went through. A person has to check.
                save_first.too_late(case_id, booking)
                do(case_id, [job for job in jobs if job is not booking])
                _tell(case, booking, Result(done=False, reason="already_passed"))
            else:
                result = do(case_id, jobs)
                if booking:
                    _tell(case, booking, result)
        except Exception as problem:  # one broken case must not hold up the rest. It stays "waiting".
            logging.error("a case could not be finished after the restart: %s", type(problem).__name__)


def _tell(case, booking, result):
    with open_file() as db:
        if result.reason == "opted_out":  # the TMS knows of a STOP that we don't
            _never_again(db, case)
        if opt_out_list.stopped(db, case["id"]):  # also when they said STOP while we were booking
            return _stay_silent(db, case)
        if not result.done:  # the stage has not moved, so another "yes" tries again with the same ticket
            _step(db, case, "conversation", "told the customer it is not confirmed", result.reason)
            return _answer(db, case["id"], _words(case, for_no(result.reason)))
        db.execute("UPDATE cases SET stage = 'booked' WHERE id = ?", [case["id"]])
        _step(db, case, "conversation", "told the customer it is booked", "the TMS has the booking")
        when = in_words(booking.day, booking.slot, india_clock.now(), case["language"])
        return _answer(db, case["id"], _words(case, "booked", when=when))


def _open_question(db, case, question, why):
    """Saves which question is open now, so a "yes" can only answer that one. Gives back the words to ask it."""
    if question != "slot":
        db.execute("UPDATE cases SET stage = 'asked', question = ? WHERE id = ?", [question, case["id"]])
        _step(db, case, "conversation", f"asked the {question} question", why)
        return _words(case, "ask_" + question)
    now = india_clock.now()
    day, slot = suggest(now)
    db.execute("UPDATE cases SET stage = 'offered', question = 'slot', offer_day = ?, offer_slot = ? WHERE id = ?",
               [day.isoformat(), slot, case["id"]])
    _step(db, case, "conversation", f"offered {day} {slot}", why)
    return _words(case, "ask_slot", when=in_words(day, slot, now, case["language"]))


def _find(db, case_id):
    case = db.execute("SELECT * FROM cases WHERE id = ?", [case_id]).fetchone()
    if case is None:
        raise LookupError("no such chat")
    return {**case, "language": for_brand(case["brand"]).language_for(case["language"])}


def _words(case, name, **blanks):
    """A ready-made sentence in the customer's language and the brand's tone."""
    return say(name, case["language"], for_brand(case["brand"]).tone, **blanks)


def _answer(db, case_id, *parts):
    text = " ".join(filter(None, parts))
    _say(db, case_id, "agent", text)
    return [text]


def _say(db, case_id, who, text):
    db.execute("INSERT INTO messages (case_id, who, text, at) VALUES (?, ?, ?, ?)",
               [case_id, who, text, india_clock.now().isoformat(timespec="seconds")])


def _step(db, case, box, what, why):
    event_log.save(db, Event(awb=case["awb"], box=box, what=what, why=why))
