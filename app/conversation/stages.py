"""Chat stages: which question the chat is on, and which slot we offered.

Both are saved in the file, so after a restart a "yes" still means the question we asked.
The stages: new -> asked -> offered (a slot) -> booked, or returned. Only insults: upset -> closed.
After a STOP: stopped, and we never write again.
"""
import logging
from datetime import date

from app.conversation import opening, two_requests
from app.conversation.suggest_answer import agreed, in_words, offered, suggest, why_not_theirs
from app.decide import allowed_actions, no_promises
from app.decide.dates_slots import why_not
from app.decide.replies import FOR_TIME, for_no, say
from app.decide.slot_after_fix import already_prepaid
from app.foundation import india_clock
from app.foundation.brand_settings import for_brand
from app.foundation.handover_shapes import Booking, Event, Prepaid, Result, Return, Stop
from app.timeline import event_log, mask_saved, opt_out_list
from app.timeline.one_file import open_file
from app.understand import ask_ai as understand
from app.understand.language import spot
from app.understand.stop_check import is_stop
from app.write_back import right_order, save_first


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
        question = _open_question(db, case, opening.first_question(case["reason"]), "first message")
        return _answer(db, case_id, opening.message(case["reason"], case["language"], case["brand"], question))


def reply(case_id, text, do=right_order.do, asked=None):
    """One message in, the replies out. `do` is Write-back: it returns when the TMS has it, or it has given up.

    `asked` is the question they were looking at, if the message had to wait in line. A yes only answers that one.
    """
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
    asked = _last_said(case, "en") if asked is None else asked
    facts, how = understand.read(case_id, text, asked)
    with open_file() as db:
        case = _find(db, case_id)
        if opt_out_list.stopped(db, case_id):  # they said STOP while the AI was reading
            return _stay_silent(db, case)
        sorry = ""
        if facts is None:  # it could be a STOP in other words, so we write nothing
            _step(db, case, "conversation", "a person has to read this message", how)
            return []
        _step(db, case, "understand", f"read as {', '.join(facts.wants)}", how)
        if "stop" in facts.wants:
            booking = two_requests.booking_before_stop(case, facts, india_clock.now())
            _never_again(db, case)
            jobs = [booking, Stop(awb=case["awb"])] if booking else [Stop(awb=case["awb"])]
        elif case["stage"] in ("booked", "returned"):
            no_money, _ = no_promises.answer(facts.wants, case["language"])
            return _answer(db, case_id, no_money, _last_said(case, case["language"]))
        else:
            job, sorry, *question = _decide(db, case, facts, seen=asked == _last_said(case, "en"))
            if job is None:
                return _answer(db, case_id, sorry, *question)
            jobs = [job]
    result = do(case_id, jobs)
    return [] if "stop" in facts.wants else _tell(case_id, job, result, sorry)


def open_question(case_id):
    """What the customer is looking at right now, in the words the AI gets."""
    with open_file() as db:
        return _last_said(_find(db, case_id), "en")


def _question(case):
    """The question that is open. Chats from before step 4 have none saved, and they were all asked about a slot."""
    return case["question"] or "slot"


def _last_said(case, language):
    """What a "yes" would answer. For the AI in English, and without the STOP line, so it can't mix those two up."""
    if case["stage"] == "returned":
        return say("already_returned", language)
    if case["stage"] != "booked" and _question(case) != "slot":
        return say("ask_" + _question(case), language)
    if not case["offer_day"]:
        return ""
    when = in_words(date.fromisoformat(case["offer_day"]), case["offer_slot"], india_clock.now(), language)
    return say("already_booked" if case["stage"] == "booked" else "ask_slot", language, when=when)


def _decide(db, case, facts, seen):
    """(what to do in the TMS or None, what we say first, the question)."""
    now, question = india_clock.now(), _question(case)
    if seen and question == "slot" and agreed(case, facts):
        booking = offered(case)
        problem = why_not(booking.day, booking.slot, now)
        if problem:
            _step(db, case, "decide", "slot refused", problem)
            return None, "" if case["wish_day"] else _words(case, "slot_gone"), _open_question(db, case, "slot", problem)
        _step(db, case, "decide", "slot allowed", "within 3 days, not a Sunday, not passed")
        return booking, ""
    step, wish, refused, no_money = two_requests.read(case, question, facts, seen, already_prepaid(db, case["id"]), now)
    two_requests.save_wish(db, case["id"], wish)
    if refused:
        _step(db, case, "decide", f"not allowed: {', '.join(sorted(refused))}", "it is not on the brand's list")
    sorry = " ".join(filter(None, [no_money, refused and _words(case, "not_possible")]))
    if step.do:
        _step(db, case, "decide", f"{step.do} allowed", f"they agreed to the {question} question")
        return (Return if step.do == "return" else Prepaid)(awb=case["awb"]), sorry
    another_time = step.ask == "slot" and why_not_theirs(now, *wish)  # then the question itself begins with a sorry
    if step.lead and not ((sorry or another_time) and step.lead in ("thanks", "not_understood", "other_time")):
        sorry = f"{sorry} {_words(case, step.lead)}".strip()
    if step.ask is None:
        db.execute("UPDATE cases SET stage = 'closed' WHERE id = ?", [case["id"]])
        _step(db, case, "conversation", "closed politely, a person can look at this chat", "only insults, twice")
        return None, sorry
    words = _open_question(db, _find(db, case["id"]), step.ask, f"they said: {', '.join(facts.wants)}")
    if step.lead == "upset":
        db.execute("UPDATE cases SET stage = 'upset' WHERE id = ?", [case["id"]])
    return None, sorry, words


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
            first = [job for job in jobs if isinstance(job, (Prepaid, Return))]
            for job in first:
                _tell(case_id, job, do(case_id, [job]))
            rest = [job for job in jobs if job not in first]
            booking = next((job for job in rest if isinstance(job, Booking)), None)
            going_back = any(isinstance(job, Return) for job in first)
            problem = booking and ("going_back" if going_back else why_not(booking.day, booking.slot, india_clock.now()))
            if problem:
                # Too late to send it again, and we can't tell if it went through. A person has to check.
                save_first.too_late(case_id, booking, problem)
                rest.remove(booking)
            result = do(case_id, rest)
            if booking and not going_back:
                _tell(case_id, booking, Result(done=False, reason=problem) if problem else result)
        except Exception as problem:  # one broken case must not hold up the rest. It stays "waiting".
            logging.error("a case could not be finished after the restart: %s", type(problem).__name__)


def _tell(case_id, job, result, sorry=""):
    """How it ended. After a switch to prepaid, the slot question is part of the same message."""
    with open_file() as db:
        case = _find(db, case_id)
        if result.reason == "opted_out":  # the TMS knows of a STOP that we don't
            _never_again(db, case)
        if opt_out_list.stopped(db, case_id):  # also when they said STOP while we were booking
            return _stay_silent(db, case)
        kind = type(job).__name__.lower()
        # When it isn't done, the stage has not moved, so another "yes" tries again with the same ticket.
        _step(db, case, "conversation", f"told the customer about the {kind}", "the TMS has it" if result.done else result.reason)
        if isinstance(job, Prepaid):
            words = _words(case, "pay_link", link=result.link) if result.done else _words(case, "not_done")
            return _answer(db, case_id, sorry, words, _open_question(db, case, "slot", "the parcel has no delivery date yet"))
        if not result.done:
            return _answer(db, case_id, _words(case, for_no(result.reason) if isinstance(job, Booking) else "not_done"))
        db.execute("UPDATE cases SET stage = ? WHERE id = ?", ["booked" if isinstance(job, Booking) else "returned", case_id])
        if isinstance(job, Return):
            return _answer(db, case_id, sorry, _words(case, "returned"))
        when = in_words(job.day, job.slot, india_clock.now(), case["language"])
        return _answer(db, case_id, _words(case, "booked", when=when))


def _open_question(db, case, question, why):
    """Saves which question is open now, so a "yes" can only answer that one. Gives back the words to ask it."""
    question = allowed_actions.may_ask(question, case["brand"])
    if question != "slot":
        db.execute("UPDATE cases SET stage = 'asked', question = ? WHERE id = ?", [question, case["id"]])
        _step(db, case, "conversation", f"asked the {question} question", why)
        return _words(case, "ask_" + question)
    now = india_clock.now()
    day, slot = suggest(now, *two_requests.wish_of(case))
    problem = why_not_theirs(now, *two_requests.wish_of(case))  # why it isn't the time they named
    db.execute("UPDATE cases SET stage = 'offered', question = 'slot', offer_day = ?, offer_slot = ? WHERE id = ?",
               [day.isoformat(), slot, case["id"]])
    _step(db, case, "conversation", f"offered {day} {slot}", why)
    question = _words(case, "ask_slot", when=in_words(day, slot, now, case["language"]))
    return f"{_words(case, FOR_TIME[problem])} {question}" if problem else question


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
