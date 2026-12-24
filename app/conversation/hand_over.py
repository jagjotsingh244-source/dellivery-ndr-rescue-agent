"""Hand over to a person: the desk can take any chat, write in it, and give it back.

While a person has it, the agent sends nothing and writes nothing to the TMS. It only saves what the customer writes.
An exact STOP still works at once, and after it a person can't write either.
When the agent itself needs a person, it says once that somebody takes over, and asks nothing more from then on.
Here is also the one list of chats that need a person, with the reason.
"""
from app.conversation.read_back import ask, find, label, step, words
from app.decide.allowed_actions import may_ask
from app.decide.replies import SENTENCES
from app.foundation import india_clock
from app.timeline import event_log, mask_saved, opt_out_list
from app.timeline.one_file import open_file
from app.write_back import give_up

UNREAD = "nobody has read their last message"
NO_REPLY = "no reply after the reminder"
WRONG_TWICE = "the pincode was wrong twice"
UNKNOWN_CITY = "we don't know the city of this pincode"
ONLY_INSULTS = "only insults, twice"
CASH = "wants to pay cash, after the link to pay online"
CIRCLES = "we asked the same question 3 times"
ASKED = "asked for a person"
NO_TIME = "none of our times suits them"
TOO_LATE = "wants it later than the 3 days we can offer"
GAVE_BACK = "gave the chat back"
STUCK = {"no", "unclear", "still_wants", "new_slot", "new_address"}  # they tried to answer, and we got no further


def take(case_id, who):
    """True if this person has the chat now. False if somebody else was faster."""
    with open_file() as db:
        got_it = db.execute("UPDATE cases SET with_person = ? WHERE id = ? AND with_person IS NULL", [who, case_id]).rowcount
        if got_it:
            step(db, find(db, case_id), f"{who} took the chat", "the agent is silent until it is given back")
        return got_it == 1


def write(case_id, who, text):
    """True if it was sent. Our records cover private parts here too, so the customer sees them covered."""
    text = mask_saved.mask(case_id, text)
    with open_file() as db:
        db.execute("BEGIN IMMEDIATE")  # so a STOP can't come in between
        case = find(db, case_id)
        if case["with_person"] != who or opt_out_list.stopped(db, case_id):
            return False
        mask_saved.save(db, case_id, "agent", text)
        step(db, case, f"{who} wrote to the customer", "a person has the chat")
        return True


def hand_back(case_id):
    """The agent goes on. It asks its open question again, so a yes can't be meant for something the person wrote."""
    with open_file() as db:
        db.execute("BEGIN IMMEDIATE")
        case = find(db, case_id)
        if case["with_person"] is None:
            return
        db.execute("UPDATE cases SET with_person = NULL, needs_person = NULL, needs_person_at = NULL WHERE id = ?", [case_id])
        give_up.checked(db, case_id)
        step(db, case, f"{case['with_person']} {GAVE_BACK}", "a person has looked at it")
        if case["stage"] in ("asked", "offered", "upset", "handed") and not opt_out_list.stopped(db, case_id):
            mask_saved.save(db, case_id, "agent", ask(db, case, case["question"] or "slot", "the agent goes on"))


def a_person_has(db, case_id):
    return db.execute("SELECT with_person FROM cases WHERE id = ?", [case_id]).fetchone()["with_person"] is not None


def needs_a_person(db, case_id, why):
    """Puts the chat on the desk's list. An unread message is never replaced: it could be a STOP."""
    db.execute("UPDATE cases SET needs_person = ?, needs_person_at = COALESCE(needs_person_at, ?) "
               "WHERE id = ? AND COALESCE(needs_person, '') NOT LIKE ?",
               [why, india_clock.now().isoformat(timespec="seconds"), case_id, UNREAD + "%"])


def takes_over(db, case, why, question=None):
    """The agent says it once, and then asks nothing more. The question stays in our file, for when a person gives it back."""
    db.execute("UPDATE cases SET stage = 'handed', question = COALESCE(?, question) WHERE id = ?", [question, case["id"]])
    needs_a_person(db, case["id"], why)
    step(db, case, "a person takes over, and the agent asks nothing more", why)
    return words(case, "person_takes_over")


def still_waiting(db, case):
    """They write while they wait for a person. We say once that it has arrived, and never ask or book anything."""
    last = db.execute("SELECT text FROM messages WHERE case_id = ? AND who = 'agent' ORDER BY id DESC LIMIT 1", [case["id"]]).fetchone()
    said = last and last["text"] in SENTENCES["person_has_it"].values()  # in any language, because they may switch
    return "" if said else words(case, "person_has_it")


def in_circles(db, case, question):
    """Did we ask this same question three times already, and did they try to answer it each time? Then a fourth time
    doesn't help. "What time?" or "any discount?" is no circle: we answer it, and they are not stuck."""
    asked, times, answered = label(case, may_ask(question, case["brand"])), 0, True
    for step in reversed(event_log.steps(db, case["awb"])):
        what = step["what"]
        if what == asked and answered:
            times, answered = times + 1, False
        elif what.startswith("read as "):
            answered = answered or bool(STUCK & set(what.removeprefix("read as ").split(", ")))
        elif what.endswith((GAVE_BACK, " is done")) or what == "case opened":
            break
    return times >= 3


def close(db, case, why, question):
    """The agent stops asking. If the customer writes again, it goes on with this question."""
    db.execute("UPDATE cases SET stage = 'closed', question = ? WHERE id = ?", [question, case["id"]])
    needs_a_person(db, case["id"], why)
    step(db, case, "closed politely, a person can look at this chat", why)


def solved(db, case_id, only=None):
    """The customer solved it, so nobody has to look any more. An unread message stays, until a person has read it, and so
    does the cash: a new time doesn't change how the parcel is paid."""
    db.execute("UPDATE cases SET needs_person = NULL, needs_person_at = NULL WHERE id = ? AND needs_person NOT LIKE ? "
               "AND needs_person != ? AND needs_person = COALESCE(?, needs_person)", [case_id, UNREAD + "%", CASH, only])


def waiting(db):
    """{case id: reason}, for the desk. Write-back's own reasons are in it too."""
    ours = db.execute("SELECT id, needs_person FROM cases WHERE needs_person IS NOT NULL AND stage != 'stopped'").fetchall()
    return {**give_up.needs_a_person(db), **dict(ours)}


def waiting_since(db):
    """{case id: when the agent could not go on by itself}. Chats from before step 5 have their last message instead."""
    ours = db.execute("SELECT id, COALESCE(needs_person_at, (SELECT MAX(at) FROM messages WHERE case_id = cases.id), opened_at) "
                      "FROM cases WHERE needs_person IS NOT NULL AND stage != 'stopped'").fetchall()
    since = dict(ours)
    for case_id, at in give_up.waiting_since(db).items():
        since[case_id] = min(at, since.get(case_id, at))
    return since
