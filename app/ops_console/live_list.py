"""Live list: every case on one screen. The ones that need a person come first, and the longest waiting is on top.

Waiting starts when the agent can't go on by itself. A chat that the agent is still helping can be days old, and is
not urgent. Neither is a customer who never replied: they are not waiting for us. The page shows no private chat link and nothing about the customer.
"""
from collections import Counter
from datetime import date
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Query
from fastapi.responses import HTMLResponse, Response

from app.conversation import hand_over
from app.intake.start_in_time import is_late
from app.timeline import numbers
from app.timeline.one_file import open_file

# The results page is here too, because it shows the same numbers. The look (css and js) is shared by all our pages.
PAGE, RESULTS, CSS, JS = (Path(__file__).with_suffix(end).read_text(encoding="utf-8") for end in (".html", ".results.html", ".look.css", ".look.js"))
FRESH = {"Cache-Control": "no-cache"}  # the browser asks again each time, so a new release never shows with an old look
AT_MOST = 200  # rows on the page. The stuck ones are first, so they are never cut off before the others
Filter = Annotated[str, Query(max_length=60)]
router = APIRouter()

# The reasons from Write-back and the TMS, in plain words. Hand over's own reasons are plain already.
WHY = {"no_answer": "The TMS did not answer", "tms_did_something_else": "The TMS saved something else",
       "slot_not_allowed": "The TMS refused the slot", "already_passed": "The slot passed while we were offline",
       "going_back": "Booking stopped, the parcel is going back", "opted_out": "The TMS says they opted out",
       "pincode_not_served": "The TMS doesn't deliver to the pincode", "pincode_wrong": "The TMS says the pincode is wrong",
       "address_incomplete": "The TMS says the address is incomplete", "no_such_shipment": "The TMS doesn't know the shipment",
       "key_not_working": "Our TMS key does not work", "unknown": "The TMS refused, reason unknown"}
STAGES = {"new": "Not started yet", "returned": "Going back to the seller", "stopped": "Said STOP", "closed": "Closed politely"}


@router.get("/desk", response_class=HTMLResponse)
def page():
    return PAGE


@router.get("/results", response_class=HTMLResponse)
def results():
    return RESULTS


@router.get("/look.css")
def css():
    return Response(CSS, media_type="text/css", headers=FRESH)


@router.get("/look.js")
def js():
    return Response(JS, media_type="text/javascript", headers=FRESH)


@router.get("/desk/cases")
def answer(brand: Filter = "", reason: Filter = "", needs_person: bool = False, language: Filter = "", status: Filter = "", find: Filter = ""):
    with open_file() as db:
        return {"numbers": numbers.count(db), **cases(db, brand, reason, needs_person, language, status, find)}


def cases(db, brand="", reason="", needs_person=False, language="", status="", find=""):
    """`status` is a name from group(). `find` is any part of the shipment number.

    "urgent" and "booked" are for the cards above the list. They ignore the filters, so a filter never hides a stuck customer.
    """
    why, since = hand_over.waiting(db), hand_over.waiting_since(db)
    every = db.execute("SELECT rowid AS number, *, (SELECT MAX(at) FROM messages WHERE case_id = cases.id) AS last "
                       "FROM cases ORDER BY COALESCE(last, opened_at) DESC, rowid DESC").fetchall()
    found = [case for case in every if brand in ("", case["brand"]) and reason in ("", case["reason"])
             and language in ("", case["language"]) and status in ("", group(case, why.get(case["id"])))
             and find.strip().upper() in case["awb"].upper() and (case["id"] in why or not needs_person)]

    def urgent(case):
        """Stuck and nobody looks at it, then stuck with a person, then never replied, then the rest, newest message first."""
        reason = why.get(case["id"])
        place = 3 if reason is None else 2 if reason == hand_over.NO_REPLY else 1 if case["with_person"] else 0
        return place, since.get(case["id"], "")
    found.sort(key=urgent)  # equal ones keep their order
    stuck = sorted((case for case in every if group(case, why.get(case["id"])) == "stuck"), key=urgent)
    booked = {}
    for case in every:
        if group(case, why.get(case["id"])) == "booked":
            booked.setdefault(case["booked_day"], Counter())[case["booked_slot"]] += 1
    return {"total": len(found), "queues": Counter(group(case, why.get(case["id"])) for case in every), "brands": sorted({case["brand"] for case in every}),
            "booked": booked, "urgent": [_row(case, why[case["id"]], since.get(case["id"])) for case in stuck[:AT_MOST]],
            "cases": [_row(case, why.get(case["id"]), since.get(case["id"])) for case in found[:AT_MOST]]}


def _row(case, why, since):
    return {"number": case["number"], "awb": case["awb"], "brand": case["brand"], "reason": case["reason"],
            "language": case["language"], "status": status(case, why), "queue": group(case, why), "needs_person": why is not None,
            "waiting_since": since, "last": case["last"] or case["opened_at"], "late": is_late(case), "test": case["test"] is not None}


def group(case, why):
    """The queue this case is in: the same order as the words in the status column."""
    if case["with_person"]:
        return "taken"
    if why:
        return "silent" if why == hand_over.NO_REPLY else "stuck"  # they are not waiting for us
    return case["stage"] if case["stage"] in STAGES else "booked" if case["booked_day"] else "waiting"


def status(case, why):
    kind = group(case, why)
    if kind == "taken":
        return f"With {case['with_person']}"
    if kind in ("stuck", "silent"):
        return WHY.get(why, why[0].upper() + why[1:])
    if kind in STAGES:
        return STAGES[kind]
    if kind == "booked":
        return f"Booked for {date.fromisoformat(case['booked_day']):%-d %b}, {case['booked_slot']}"
    return "Waiting for the customer"
