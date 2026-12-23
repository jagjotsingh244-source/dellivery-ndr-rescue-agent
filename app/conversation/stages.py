"""Chat stages: which question the chat is on, and which slot we offered.

Both are saved in the file, so after a restart a "yes" still means the slot we asked about.
The stages: new -> offered -> booked. After a STOP: stopped, and we never write again.
"""
import logging
from datetime import date

from app.conversation.suggest_answer import in_words, suggest
from app.decide.dates_slots import why_not
from app.foundation import india_clock
from app.foundation.handover_shapes import Booking, Event, Result, Stop
from app.timeline import event_log, mask_saved, opt_out_list
from app.timeline.one_file import open_file
from app.understand import stand_in as understand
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
        return _offer(db, case, f"Hi! We couldn't deliver your {case['brand']} order. ", "first message")


def reply(case_id, text, do=right_order.do):
    """One message in, the replies out. `do` is Write-back: it returns when the TMS has it, or it has given up."""
    if is_stop(text):  # before anything else, so it works even when the AI is down
        return _stop(case_id, text, do)
    text = mask_saved.mask(case_id, text)  # from here on, nobody sees the private parts
    now = india_clock.now()
    with open_file() as db:
        case = _find(db, case_id)
        _say(db, case_id, "customer", text)
        if opt_out_list.stopped(db, case_id):
            return _stay_silent(db, case)
        language = spot(text, case["language"])
        if language != case["language"]:
            db.execute("UPDATE cases SET language = ? WHERE id = ?", [language, case_id])
            _step(db, case, "understand", f"language is now {language}", f"it was {case['language']}")
        facts = understand.read(text)
        _step(db, case, "understand", f"read as {', '.join(facts.wants)}", "stand-in: knows only the word yes")
        if case["stage"] == "booked":
            return _answer(db, case_id, f"Your delivery is already booked for {case['offer_day']}, {case['offer_slot']}.")
        if facts.wants != ("yes",):  # "yes, but come on Friday" is not a yes to our slot
            return _offer(db, case, "Sorry, I didn't get that. ", "answer not clear")
        booking = Booking(awb=case["awb"], day=date.fromisoformat(case["offer_day"]), slot=case["offer_slot"])
        problem = why_not(booking.day, booking.slot, now)
        if problem:
            _step(db, case, "decide", "slot refused", problem)
            return _offer(db, case, "Sorry, that time is no longer available. ", problem)
        _step(db, case, "decide", "slot allowed", "within 3 days, not a Sunday, not passed")

    return _tell(case, booking, do(case_id, [booking]))


def _stop(case_id, text, do):
    """First our own list, so we are silent from now on. Then the TMS."""
    with open_file() as db:
        case = _find(db, case_id)
        _say(db, case_id, "customer", text)
        if opt_out_list.stopped(db, case_id):
            return _stay_silent(db, case)
        opt_out_list.add(db, case_id)
        db.execute("UPDATE cases SET stage = 'stopped' WHERE id = ?", [case_id])
        _step(db, case, "understand", "read as stop", "the whole message is a stop word")
    do(case_id, [Stop(awb=case["awb"])])
    return []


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
        if opt_out_list.stopped(db, case["id"]):  # they said STOP while we were booking
            return _stay_silent(db, case)
        if not result.done:  # the stage has not moved, so another "yes" tries again with the same ticket
            _step(db, case, "conversation", "told the customer it is not confirmed", result.reason)
            return _answer(db, case["id"], "Sorry, I couldn't confirm your delivery slot. "
                                           "I've asked our team to check it for you.")
        db.execute("UPDATE cases SET stage = 'booked' WHERE id = ?", [case["id"]])
        _step(db, case, "conversation", "told the customer it is booked", "the TMS has the booking")
        when = in_words(booking.day, booking.slot, india_clock.now())
        return _answer(db, case["id"], f"Done! Your delivery is booked for {when}.")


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
