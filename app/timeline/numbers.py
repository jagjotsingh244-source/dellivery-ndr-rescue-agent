"""The desk's numbers: contacted, resolved, rescued %, time to resolve and rupees per rescue.

Rescued means the customer agreed to a new slot and the TMS accepted it. A yes alone is not enough, because without the
TMS no driver comes. Each number is counted from what is saved in our file, and the timeline has the step that proves it.
"""
from datetime import datetime
from statistics import median

# For each chat and each kind of job, only the newest try counts: an unconfirmed change means we don't know the slot.
DONE = """SELECT case_id, action FROM writes AS w WHERE state = 'done' AND action IN ('reattempt', 'rto', 'opt-out')
    AND id = (SELECT MAX(id) FROM writes WHERE case_id = w.case_id AND action = w.action)"""

# When the TMS confirmed it: the first "done" step after the last time we sent that ticket.
CONFIRMED = """SELECT w.case_id, COALESCE(started_at, opened_at) AS started,
    (SELECT at FROM events WHERE awb = cases.awb AND box = 'write_back' AND what LIKE 'done:%' AND id >
        (SELECT MAX(id) FROM events WHERE awb = cases.awb AND why = 'ticket ' || w.ticket) ORDER BY id LIMIT 1) AS done
    FROM writes AS w JOIN cases ON cases.id = w.case_id
    WHERE state = 'done' AND action IN ('reattempt', 'rto', 'opt-out')"""


def count(db):
    contacted = db.execute("SELECT COUNT(DISTINCT case_id) FROM messages WHERE who = 'agent'").fetchone()[0]
    done = db.execute(DONE).fetchall()
    resolved, saved = {row["case_id"] for row in done}, len(rescued(db))
    rupees = db.execute("SELECT TOTAL(rupees) FROM ai_calls").fetchone()[0]
    minutes = _minutes(db)
    return {"contacted": contacted, "resolved": len(resolved), "rescued": saved,
            "rescued_percent": round(100 * saved / contacted) if contacted else None,
            "minutes_to_resolve": round(median(minutes)) if minutes else None,
            "rupees_per_rescue": rupees / saved if saved else None}


def rescued(db):
    """The chats with a delivery slot that the TMS has confirmed, and that were not sent back afterwards."""
    done = db.execute(DONE).fetchall()
    return ({row["case_id"] for row in done if row["action"] == "reattempt"}
            - {row["case_id"] for row in done if row["action"] == "rto"})


def _minutes(db):
    """For each resolved chat, from our first message to the first result. A later change doesn't make it slower."""
    first = {}
    for row in db.execute(CONFIRMED):
        if row["done"]:  # tickets from step 1 have no such step
            took = datetime.fromisoformat(row["done"]) - datetime.fromisoformat(row["started"])
            first[row["case_id"]] = min(first.get(row["case_id"], took), took)
    return [max(took.total_seconds(), 0) / 60 for took in first.values()]
