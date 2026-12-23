"""One reminder: no answer for an hour, so we ask once more. Still nothing an hour later, so a person has a look.

One per chat, ever, and only in the daytime. Never after a STOP, a booking, a return or a polite closing, and never
while a person has the chat. It runs from Intake's timer, and what it did is in our file, so a restart changes nothing.
"""
import logging
from datetime import datetime, timedelta

from app.conversation import hand_over
from app.conversation.read_back import ask, find, step, words
from app.decide.replies import say
from app.foundation import india_clock
from app.timeline import mask_saved, opt_out_list
from app.timeline.one_file import open_file

# The brief gives no times, so these are our own choice.
WAIT = timedelta(hours=1)  # before the reminder, and again before a person has to look
DAY_STARTS, DAY_ENDS = 9, 21  # India time

# Chats where we spoke last, on a question that is still open. After a booking there is nothing to remind them of.
SILENT = """SELECT cases.id, at FROM cases
    JOIN messages ON messages.id = (SELECT MAX(id) FROM messages WHERE case_id = cases.id)
    WHERE who = 'agent' AND stage IN ('asked', 'offered', 'upset') AND booked_day IS NULL AND with_person IS NULL
    AND (reminded_at IS NULL OR needs_person IS NULL)"""


def look():
    """One round over all silent chats."""
    with open_file() as db:
        silent = [row["id"] for row in db.execute(SILENT) if _long_enough(row)]
    for case_id in silent:
        try:
            _one_chat(case_id)
        except Exception as problem:  # one broken chat must not hold up the others
            logging.error("a reminder failed: %s", type(problem).__name__)


def _one_chat(case_id):
    with open_file() as db:
        db.execute("BEGIN IMMEDIATE")  # one at a time. So a second run sees that the first one has done it
        row = db.execute(SILENT + " AND cases.id = ?", [case_id]).fetchone()
        case = find(db, case_id)
        if row is None or not _long_enough(row) or case["stage"] == "returned" or opt_out_list.stopped(db, case_id):
            return
        now = india_clock.now()
        if case["reminded_at"]:
            hand_over.needs_a_person(db, case_id, hand_over.NO_REPLY)
            step(db, case, "a person can look at this chat", hand_over.NO_REPLY)
        elif DAY_STARTS <= now.hour < DAY_ENDS:
            question = ask(db, case, case["question"] or "slot", "reminder: no answer for an hour")
            db.execute("UPDATE cases SET reminded_at = ?, stage = ? WHERE id = ?", [now.isoformat(), case["stage"], case_id])
            mask_saved.save(db, case_id, "agent", " ".join(
                [words(case, "reminder", brand=case["brand"]), question, say("send_stop", case["language"])]))


def _long_enough(row):
    return india_clock.now() - datetime.fromisoformat(row["at"]) >= WAIT
