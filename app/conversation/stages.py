"""Chat stages: takes one message in, passes it through the other parts in a fixed order, and gives the reply back.

Which question is open is saved in the file, so after a restart a "yes" still means the question we asked.
The stages: new -> asked -> offered (a slot) -> booked, or returned. Only insults: upset -> closed. A person is needed: handed.
After a STOP: stopped, and we never write again.
"""
import logging
from datetime import date, datetime, timedelta

from app.conversation import change_of_mind, hand_over, opening, two_requests
from app.conversation.read_back import ask, find, for_customer, job_for, knows_how, last_said, question_of, step, words
from app.conversation.suggest_answer import LATER, agreed, asks, in_words, left, turned_down_times, why_not_theirs
from app.decide import no_promises, pincode_first, returns
from app.decide.dates_slots import why_not
from app.decide.replies import FOR_NO, FOR_TIME, SENTENCES, for_no, say
from app.decide.slot_after_fix import already_prepaid
from app.foundation import india_clock
from app.foundation.brand_settings import for_brand
from app.foundation.handover_shapes import Address, Booking, Prepaid, Result, Return, Stop
from app.timeline import mask_saved, opt_out_list
from app.timeline.one_file import open_file
from app.understand import ask_ai as understand
from app.understand.language import spot
from app.understand.stop_check import is_stop
from app.write_back import give_up, right_order, save_first

TRY_FOR = timedelta(hours=1)  # our own choice. After that only a person can still solve it


def start(case_id):
    """The first message. It goes out once, even if two parts of the agent start the same chat."""
    with open_file() as db:
        db.execute("BEGIN IMMEDIATE")
        case = find(db, case_id)
        if case["stage"] != "new":
            return [m["text"] for m in db.execute("SELECT text FROM messages WHERE case_id = ? ORDER BY id LIMIT 1",
                                                  [case_id])]
        if opt_out_list.stopped(db, case_id):
            return _stay_silent(db, case)
        if hand_over.a_person_has(db, case_id):
            return []
        db.execute("UPDATE cases SET started_at = ? WHERE id = ?", [india_clock.now().isoformat(), case_id])
        if returns.sent_back(db, case):  # in another chat, so there is nothing left to ask
            _ended(db, case_id, "returned")
            return _answer(db, case_id, words(case, "already_returned"), say("send_stop", case["language"]))
        question = ask(db, case, opening.first_question(case["reason"]), "first message")
        return _answer(db, case_id, opening.message(case["reason"], case["language"], case["brand"], question))


def reply(case_id, text, do=right_order.do, asked=None):
    """One message in, the replies out. `do` is Write-back: it returns when the TMS has it, or it has given up.

    `asked` is the question they were looking at, if the message had to wait in line. A yes only answers that one.
    """
    if is_stop(text):  # before anything else, so it works even when the AI is down
        return _stop(case_id, text, do)
    with open_file() as db:
        case = find(db, case_id)
    safe = mask_saved.mask(case_id, text, question_of(case))  # our file and the AI only ever get this one
    with open_file() as db:
        mask_saved.save(db, case_id, "customer", safe)
        if opt_out_list.stopped(db, case_id):
            return _stay_silent(db, case)
        if hand_over.a_person_has(db, case_id):
            return []
        hand_over.solved(db, case_id, only=hand_over.NO_REPLY)
        db.execute("UPDATE cases SET try_again = NULL WHERE id = ?", [case_id])  # now only their next yes counts
        language = for_brand(case["brand"]).language_for(spot(safe, case["language"]))
        if language != case["language"]:
            db.execute("UPDATE cases SET language = ? WHERE id = ?", [language, case_id])
            step(db, case, f"language is now {language}", f"it was {case['language']}", "understand")
    # The AI and the pincode check take a second or two. Our file is closed meanwhile, so other chats don't have to wait.
    asked = last_said(case) if asked is None else asked
    facts, how = understand.read(case_id, safe, asked)
    facts = understand.really_stop(text, facts)
    if case["stage"] == "offered" and case["offer_day"]:
        facts = understand.yes_and_our_time(text, facts, date.fromisoformat(case["offer_day"]), case["offer_slot"])
    draft = facts and pincode_first.look(case, text, question_of(case) if asked == last_said(case) else None, set(facts.wants))
    with open_file() as db:
        case = find(db, case_id)
        if opt_out_list.stopped(db, case_id):  # they said STOP while the AI was reading
            return _stay_silent(db, case)
        if hand_over.a_person_has(db, case_id):
            return []
        if facts is None:  # it could be a STOP in other words, so we write nothing
            step(db, case, "a person has to read this message", how)
            hand_over.needs_a_person(db, case_id, f"{hand_over.UNREAD}: {how}")
            return []
        step(db, case, f"read as {', '.join(facts.wants)}", how, "understand")
        sorry = ""
        if case["stage"] == "handed" and "stop" not in facts.wants:  # a person takes over, so we ask and book nothing
            answer = hand_over.still_waiting(db, case)
            return _answer(db, case_id, answer) if answer else []
        if "stop" in facts.wants:
            booking = case["stage"] != "handed" and two_requests.booking_before_stop(case, facts, india_clock.now())
            _never_again(db, case)
            jobs = [booking, Stop(awb=case["awb"])] if booking else [Stop(awb=case["awb"])]
        else:
            job, sorry, *question = _decide(db, case, facts, asked == last_said(case), draft, asks(text))
            if job is None:
                return _answer(db, case_id, sorry, *question)
            jobs = [job]
    result = do(case_id, jobs)
    if "stop" in facts.wants:
        _later(case_id, result)
        return []
    return _tell(case_id, job, result, sorry)


def open_question(case_id):
    """What the customer is looking at right now, in the words the AI gets."""
    with open_file() as db:
        return last_said(find(db, case_id))


def _decide(db, case, facts, seen, draft, a_question):
    """(what to do in the TMS or None, what we say first, the question). What we do is always what we last asked."""
    now, question = india_clock.now(), question_of(case)
    if case["stage"] == "returned":  # the TMS would still say OK to a booking, so this comes before everything else
        money = no_promises.answer(facts.wants, case["language"])[0] or ("ask_brand" in facts.wants and words(case, "ask_brand"))
        return None, money or "", words(case, "already_returned")
    if "person" in facts.wants:
        return None, hand_over.takes_over(db, case, hand_over.ASKED)
    if a_question and question == "slot" and facts.wants == ("yes",):  # the AI missed the question, so we don't book on it
        facts = facts.model_copy(update={"wants": ("unclear",)})
    if "yes" in facts.wants and not a_question:  # "ok yes, I'll ask them" right after our answer is a yes, and we don't say it twice
        told = {name for name in ("our_rules", "ask_brand") if name in facts.wants and _just_told(db, case, name)}
        facts = facts.model_copy(update={"wants": tuple(want for want in facts.wants if want not in told)})
    prepaid, asks_the_hour, special = already_prepaid(db, case["id"]), "what_time" in facts.wants, "special_wish" in facts.wants
    again = seen and question == "slot" and two_requests.repeats(case, facts)
    yes = seen and question == "slot" and agreed(case, facts) and all(
        not a_question and _just_told(db, case, name) for name in (asks_the_hour and "no_exact_hour", special and "cannot_promise", "night" in facts.wants and "no_night") if name)
    asks_our_rules = "our_rules" in facts.wants
    facts, question, remarks = two_requests.remarks(case, facts, question, draft, prepaid, now)
    if "keep_address" in remarks:  # what they had sent of a new one is not needed any more
        pincode_first.forget(case["id"])
        draft = pincode_first.Draft()
    if "no_night" in remarks and not yes and _just_told(db, case, "no_night"):  # they ask for the same thing again
        remarks.remove("no_night")
        again = question == "slot"
    if "no_sunday_night" in remarks and _just_told(db, case, "no_sunday_night"):
        remarks.remove("no_sunday_night")
        remarks += ["our_rules"] if asks_our_rules else []
        again, explained = not asks_our_rules and question == "slot", True
    else:
        explained = bool({"no_sunday_night", "slot_sunday"} & set(remarks))  # why we can't come then is in our answer already
    if "no_cash_now" in remarks:  # the desk sees it. The delivery time is still ours to find
        hand_over.needs_a_person(db, case["id"], hand_over.CASH)
    if yes:
        booking = job_for(case)
        problem = why_not(booking.day, booking.slot, now)
        if problem:
            step(db, case, "slot refused", problem, "decide")
            return None, "" if case["wish_day"] else words(case, "slot_gone"), ask(db, case, "slot", problem)
        step(db, case, "slot allowed", "within 3 days, not a Sunday, not passed", "decide")
        said = [words(case, name) for name in remarks if name not in ("welcome", "sorry_for_that")]
        return booking, " ".join(([_hour(case, booking.slot)] if asks_the_hour else []) + said)
    next_, wish, refused, no_money = two_requests.read(case, facts, question, seen, draft, prepaid, now)
    two_requests.save_wish(db, case["id"], wish)
    knew = LATER in (case["refused"] or "").split(",")
    case["refused"] = two_requests.turned_down(case, facts, set(facts.wants), question if seen else None, now)
    if "slot_too_far" in remarks and not knew:
        case["refused"] = ",".join(filter(None, [case["refused"], LATER]))
    db.execute("UPDATE cases SET refused = ? WHERE id = ?", [case["refused"], case["id"]])
    if refused:
        step(db, case, f"not allowed: {', '.join(sorted(refused))}", "it is not on the brand's list", "decide")
    if draft.problem:
        what = f"wrong pincode, number {draft.wrong}" if draft.problem in pincode_first.WRONG else "pincode not used"
        step(db, case, what, draft.problem, "decide")
    about = "what_parcel" in facts.wants and words(case, "about_parcel", brand=case["brand"])
    sorry = " ".join(filter(None, [about, no_money, refused and words(case, "not_possible"),
                                   *(words(case, name) for name in remarks if name != "welcome")]))
    if next_.do:
        step(db, case, f"{next_.do} allowed", f"they agreed to the {question} question", "decide")
        return job_for(case), sorry
    problem = why_not_theirs(now, *wish)  # why we can't come at the time they named
    if next_.lead == "already_booked":
        problem = problem if "new_slot" in facts.wants and "slot_too_far" not in remarks else None
        booked = change_of_mind.booked(case)
        if remarks == ["welcome"]:
            change_of_mind.already_booked(db, case)
            return None, words(case, "see_you", when=in_words(booked.day, booked.slot, now, case["language"]))
        if asks_the_hour:
            sorry = f"{sorry} {_hour(case, booked.slot)}".strip()
        return None, sorry, problem and words(case, FOR_TIME[problem]), change_of_mind.already_booked(db, case)
    names_a_day = facts.day and "new_slot" in facts.wants
    knows_why = _told(db, case, FOR_TIME[problem]) or (problem == "sunday" and _told(db, case, "no_sunday_night")) if problem else False
    if explained or (knows_why and not names_a_day):
        problem, explained = None, True
    if next_.ask == "slot" and "slot_too_far" in remarks and knew:  # they are away longer than we can wait
        if _told(db, case, "cannot_hold"):
            return None, "", hand_over.takes_over(db, case, hand_over.TOO_LATE)
        return None, words(case, "cannot_hold"), ask(db, case, "return", "they can't take it within 3 days")
    stuck = _stuck(db, find(db, case["id"]), next_, draft, facts, question, now)
    if stuck:
        return None, sorry, hand_over.takes_over(db, case, stuck, "pincode" if stuck == hand_over.UNKNOWN_CITY else None)
    if asks_the_hour and "new_slot" in facts.wants and question == "slot" and _just_told(db, case, "no_exact_hour"):
        asks_the_hour, again = False, True  # "but I said 5 pm": they heard our answer, so we don't say it twice in a row
    elif again and not sorry and _just_told(db, case, "not_booked_yet"):
        asks_the_hour, again = True, False
    if again and not sorry:
        sorry = words(case, "not_booked_yet")
    elif "welcome" in remarks:
        sorry = f"{sorry} {words(case, 'welcome')}".strip()
    begins_with_sorry = sorry or asks_the_hour or (next_.ask == "slot" and problem)
    lead = next_.lead
    if lead == "thanks" and (facts.bad_day or facts.bad_slots):
        lead = "other_time"
    elif lead == "thanks" and next_.ask == "slot" and "new_slot" in facts.wants and not (facts.day or facts.slot):
        lead = "which_time"  # another day, but they don't say which, or it's one that the AI could not place
    elif lead in ("thanks", "other_time") and next_.ask == "slot" and not (facts.day or facts.slot) and (
            turned_down_times(case["refused"]) > 1 or _told(db, case, "cannot_hold")):
        lead = "which_time"
    if lead == "slot_too_far" and "our_rules" in remarks:  # the rules say it already
        lead = None
    if lead in ("thanks", "other_time") and _just_told(db, case, lead):  # nobody says "thank you" in every message
        lead = None
    if lead and not (begins_with_sorry and lead in ("thanks", "not_understood", "other_time")):
        sorry = f"{sorry} {words(case, lead)}".strip()
    if next_.ask == "pincode_or_return" and draft.problem:
        hand_over.needs_a_person(db, case["id"], hand_over.WRONG_TWICE)
    if next_.ask is None:
        hand_over.close(db, case, hand_over.ONLY_INSULTS, question)
        return None, sorry
    question = ask(db, find(db, case["id"]), next_.ask, f"they said: {', '.join(facts.wants) or 'no request'}",
                   short=not again and knows_how(db, case), explained=explained)
    now_open = find(db, case["id"])
    if asks_the_hour:
        sorry = f"{sorry} {_hour(case, now_open['offer_slot'] if question_of(now_open) == 'slot' else None)}".strip()
    if next_.lead == "upset":
        _ended(db, case["id"], "upset")
    if question_of(now_open) == "slot" and f"{sorry} {question}".strip() == _last(db, case):  # never the same reply twice in a row
        when = in_words(job_for(now_open).day, now_open["offer_slot"], now, case["language"])
        return None, words(case, "not_booked_yet"), words(case, "ask_slot", when=when)
    return None, "" if f"{sorry} {question}".strip() == _last(db, case) else sorry, question


def _stuck(db, case, next_, draft, facts, question, now):
    """Why the agent can't get any further by itself, or None. Then it doesn't ask the same thing once more."""
    if draft.problem == "city_unknown":  # an older "shall we come?" must not be open any more: that is for the old address
        return hand_over.UNKNOWN_CITY
    if draft.problem in pincode_first.WRONG and draft.wrong > 2:
        return hand_over.WRONG_TWICE
    if question == "slot" and "no" in facts.wants and next_.ask in ("slot", "want_it") and turned_down_times(case["refused"]) > 2:
        return hand_over.NO_TIME
    if next_.ask == "slot" and not left(now, case["refused"]):
        return hand_over.NO_TIME
    return hand_over.CIRCLES if next_.ask and hand_over.in_circles(db, case, next_.ask) else None


def _hour(case, slot):
    """We only know the part of the day, so we never promise an hour."""
    return " ".join(words(case, name) for name in ("no_exact_hour", slot and f"hour_{slot}") if name)


def _told(db, case, name):
    """Have we said this sentence in this chat, in any language? The days in it may be others."""
    return any(sentence.partition("{")[0] in row["text"] for row in db.execute("SELECT text FROM messages WHERE case_id = ? AND who = 'agent'", [case["id"]])
               for sentence in SENTENCES[name].values())


def _just_told(db, case, name):
    """"Ok, but when?" is no yes yet, and neither is "ok, but call me first". Right after our answer to that, it is."""
    return words(case, name) in _last(db, case)


def _last(db, case):
    last = db.execute("SELECT text FROM messages WHERE case_id = ? AND who = 'agent' ORDER BY id DESC LIMIT 1", [case["id"]]).fetchone()
    return last["text"] if last else ""


def _stop(case_id, text, do):
    """First our own list, so we are silent from now on. Then the TMS."""
    with open_file() as db:
        case = find(db, case_id)
        mask_saved.save(db, case_id, "customer", text)
        if opt_out_list.stopped(db, case_id):
            return _stay_silent(db, case)
        step(db, case, "read as stop", "the whole message is a stop word", "understand")
        _never_again(db, case)
    _later(case_id, do(case_id, [Stop(awb=case["awb"])]))
    return []


def _never_again(db, case):
    """On our own list, so we are silent from now on, whatever the TMS does."""
    opt_out_list.add(db, case["id"])
    _ended(db, case["id"], "stopped")


def _stay_silent(db, case):
    _ended(db, case["id"], "stopped")
    step(db, case, "sent nothing", "the customer said STOP")
    return []


def _ended(db, case_id, stage):
    db.execute("UPDATE cases SET stage = ? WHERE id = ?", [stage, case_id])
    if stage in ("stopped", "returned"):
        pincode_first.forget(case_id)


def after_restart(unfinished, do=right_order.do):
    """Finishes what a restart interrupted, and tells the customer how it ended."""
    for case_id, jobs in unfinished.items():
        try:
            first = [job for job in jobs if isinstance(job, (Address, Prepaid, Return))]
            for job in first:
                _tell(case_id, job, do(case_id, [job]))
            rest = [job for job in jobs if job not in first]
            booking = next((job for job in rest if isinstance(job, Booking)), None)
            with open_file() as db:
                going_back = find(db, case_id)["stage"] == "returned" or any(isinstance(job, Return) for job in first)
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


def not_answered():
    """Chats where the TMS did not answer, and it's time to try again. Each time we wait twice as long as before."""
    now = india_clock.now()
    with open_file() as db:
        first = give_up.waiting_since(db)
        rows = db.execute("SELECT id, try_again FROM cases WHERE try_again IS NOT NULL ORDER BY try_again").fetchall()
    last = {row["id"]: datetime.fromisoformat(row["try_again"]) for row in rows if row["id"] in first}
    return [case_id for case_id, at in last.items() if now - at >= at - datetime.fromisoformat(first[case_id])]


def try_again(case_id, do=right_order.do):
    """Sends what they said yes to once more, with the same ticket. False if the TMS still does not answer: then we
    say nothing, because they know already and the desk has it."""
    with open_file() as db:
        job = _still_wanted(db, find(db, case_id))
        if job is None:
            db.execute("UPDATE cases SET try_again = NULL WHERE id = ?", [case_id])
            return True
    result = do(case_id, [job])
    if result.reason == "no_answer" or isinstance(job, Stop):
        _later(case_id, result)
        return result.reason != "no_answer"
    _tell(case_id, job, result)
    return True


def _still_wanted(db, case):
    """The job that got no answer, if nothing has changed since: no message from them, and no person who had a look."""
    since = give_up.waiting_since(db).get(case["id"])
    if since is None or india_clock.now() - datetime.fromisoformat(since) > TRY_FOR or hand_over.a_person_has(db, case["id"]):
        return None
    if opt_out_list.stopped(db, case["id"]):
        job = Stop(awb=case["awb"])
    elif case["stage"] == "returned" or (question_of(case) == "confirm_address" and not pincode_first.address(case["id"])):
        return None  # a restart forgets a new address
    else:
        job = job_for(case)
    if isinstance(job, Booking) and why_not(job.day, job.slot, india_clock.now()):
        return None
    return job if job and save_first.got_no_answer(db, case["id"], job) else None


def _later(case_id, result):
    """Notes when we last tried, if the TMS did not answer. Intake's timer tries again."""
    now = None if result.done else india_clock.now().isoformat(timespec="seconds")
    with open_file() as db:
        db.execute("UPDATE cases SET try_again = ? WHERE id = ?", [now, case_id])


def _tell(case_id, job, result, sorry=""):
    """How it ended. After a fix, the slot question is part of the same message."""
    _later(case_id, result)
    with open_file() as db:
        case = find(db, case_id)
        if result.reason == "opted_out":  # the TMS knows of a STOP that we don't
            _never_again(db, case)
        if opt_out_list.stopped(db, case_id):  # also when they said STOP while we were booking
            return _stay_silent(db, case)
        # When it isn't done, the stage has not moved, so another "yes" tries again.
        step(db, case, f"the {type(job).__name__.lower()} is {'done' if result.done else 'not done'}",
             "the TMS has it" if result.done else result.reason)
        if result.done:
            hand_over.solved(db, case_id)
        if isinstance(job, Prepaid):
            how = words(case, "pay_link", link=result.link) if result.done else words(case, "not_done")
            return _answer(db, case_id, sorry, how, change_of_mind.then_the_slot(db, case))
        if isinstance(job, Address):
            return _answer(db, case_id, sorry, *_after_address(db, case, result))
        if not result.done:
            if isinstance(job, Booking) and result.reason != "slot_not_allowed":
                change_of_mind.not_sure(db, case_id)
            return _answer(db, case_id, words(case, for_no(result.reason) if isinstance(job, Booking) else "not_done"))
        if isinstance(job, Return):
            _ended(db, case_id, "returned")
            return _answer(db, case_id, sorry, words(case, "returned"))
        change_of_mind.keep(db, case, job)
        when = in_words(job.day, job.slot, india_clock.now(), case["language"])
        return _answer(db, case_id, words(case, "booked", when=when), sorry)


def _after_address(db, case, result):
    if result.done:
        also = pincode_first.forget(case["id"])
        if also.pay_online and not already_prepaid(db, case["id"]):
            return words(case, "address_saved"), ask(db, case, "pay_online", "they also asked for this")
        return words(case, "address_saved"), change_of_mind.then_the_slot(db, case)
    if result.reason in pincode_first.WRONG:  # the check said yes, but the TMS now says no
        again = pincode_first.refused(case["id"]) > 1
        return words(case, result.reason), ask(db, case, "pincode_or_return" if again else "pincode", result.reason)
    if result.reason in FOR_NO:
        return words(case, FOR_NO[result.reason]), ask(db, case, "right_address", result.reason)
    return (words(case, "not_done"),)


def _answer(db, case_id, *parts):
    """Saves our answer and gives it back. The saved one is covered, the customer's own one is not."""
    if hand_over.a_person_has(db, case_id):  # they took the chat while we were busy
        return []
    text = " ".join(filter(None, parts))
    mask_saved.save(db, case_id, "agent", text)
    return [for_customer(case_id, text)]
