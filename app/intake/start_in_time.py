"""Start within 30 minutes: the first message goes out while the customer still remembers the missed delivery.

A late case still gets its message, but after the ones we can reach in time. The desk sees which were late.
"""
from datetime import datetime, timedelta

from app.conversation import stages
from app.foundation import india_clock
from app.timeline.one_file import open_file

LIMIT = timedelta(minutes=30)


def start_waiting():
    """Starts every chat that hasn't started, also the ones a restart interrupted."""
    with open_file() as db:
        waiting = db.execute("SELECT * FROM cases WHERE stage = 'new' "
                             "AND id NOT IN (SELECT case_id FROM judge_keys)").fetchall()  # the test door starts those
    for case in sorted(waiting, key=lambda case: (is_late(case), case["failed_at"] or "")):
        stages.start(case["id"])


def is_late(case):
    """Did more than 30 minutes pass between the failed delivery and our first message, or now?"""
    if case["failed_at"] is None:
        return False  # opened in step 1, before we saved the time
    until = datetime.fromisoformat(case["started_at"]) if case["started_at"] else india_clock.now()
    return until - datetime.fromisoformat(case["failed_at"]) > LIMIT
