"""Chat and timeline: one case, with the conversation next to every step the agent took. From here a person takes over.

The steps show how we read a message, what we decided and what the TMS saved, so the desk can see where it went wrong.
While a person has the chat, the agent is silent until they give it back. No timer brings it back earlier.
"""
import time
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, HTTPException, Response
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, StringConstraints

from app.channels.web_chat import Message
from app.conversation import hand_over
from app.foundation.brand_settings import ACTIONS, BRANDS, for_brand
from app.ops_console.live_list import WHY, group, status
from app.foundation.keys_and_switches import read_settings
from app.timeline import event_log, mask_saved, opt_out_list
from app.timeline.one_file import open_file
from app.tms_client.retry import call
from app.tms_client.right_key import TmsSaidNo, key_for

WAIT = 5  # seconds for the TMS. The rest of the page is there already.
PAGE = Path(__file__).with_suffix(".html").read_text(encoding="utf-8")
router = APIRouter(prefix="/desk/{number}")
# A name, and not a phone number, because the timeline keeps it for good.
Name = Annotated[str, StringConstraints(strip_whitespace=True, max_length=30, pattern=r"^[^\W\d_][^\d<>]*$")]


class Person(BaseModel):
    who: Name


class Words(Message):
    who: Name


@router.get("", response_class=HTMLResponse)
def page(number: int):
    _case(number)
    return PAGE


@router.get("/chat")
def answer(number: int):
    _case(number)
    with open_file() as db:
        return show(db, number)


@router.get("/customer")
def customer(number: int, response: Response):
    """The real name, number and address, for people only. Straight from the TMS: never saved, logged or sent to the AI."""
    response.headers["Cache-Control"] = "no-store"
    case = _case(number)
    failed = mask_saved.known(case["id"])
    with open_file() as db:
        key = key_for(db, case["id"], read_settings().tms_key)
    try:
        # Not live: opening a page may never use up the calls that a waiting customer needs.
        now = call(key, "GET", "/v1/shipments/" + case["awb"], live=False, give_up_at=time.monotonic() + WAIT)["address"]
    except (TmsSaidNo, OSError):
        failed = None
    if failed is None:
        raise HTTPException(503, "The delivery system didn't answer. Open the page again in a minute.")
    street = [now.get("line1"), now.get("landmark"), f"{now.get('city') or ''} {now.get('pincode') or ''}".strip()]
    return {"name": failed["customer"].get("name"), "phone": failed["customer"].get("phone"), "address": ", ".join(filter(None, street))}


@router.post("/take")
def take(number: int, person: Person):
    if not hand_over.take(_case(number)["id"], person.who):
        raise HTTPException(409, f"{_case(number)['with_person'] or 'Somebody else'} already has this chat.")
    return {"ok": True}


@router.post("/write")
def write(number: int, words: Words):
    if not hand_over.write(_case(number)["id"], words.who, words.text):
        raise HTTPException(409, "Not sent. Either you don't have this chat, or the customer said STOP.")
    return {"ok": True}


@router.post("/back")
def back(number: int, person: Person):
    case = _case(number)
    if case["with_person"] != person.who:
        raise HTTPException(409, "You don't have this chat, so you can't give it back.")
    hand_over.hand_back(case["id"])
    return {"ok": True}


def show(db, number):
    case = db.execute("SELECT * FROM cases WHERE rowid = ?", [number]).fetchone()
    why = hand_over.waiting(db).get(case["id"])
    opened = case["opened_at"][:19]  # whole seconds, like the steps. Older steps belong to an earlier case of this parcel
    messages = db.execute("SELECT who, text, at FROM messages WHERE case_id = ? ORDER BY id", [case["id"]])
    return {"awb": case["awb"], "brand": case["brand"], "reason": case["reason"], "with_person": case["with_person"],
            "language": case["language"], "queue": group(case, why),
            "status": status(case, why), "needs_person": why is not None, "stopped": opt_out_list.stopped(db, case["id"]),
            "settings": settings(case["brand"]),
            "messages": [dict(message) for message in messages],
            "steps": [{**step, "why": WHY.get(step["why"], step["why"])} for step in event_log.steps(db, case["awb"]) if step["at"] >= opened]}


def settings(brand):
    """The same settings the agent uses, so the desk always sees what is true for this chat."""
    ours = for_brand(brand)
    return {"own": brand in BRANDS, "tone": ours.tone, "languages": ours.languages, "actions": {action: action in ours.actions for action in ACTIONS}}


def _case(number):
    with open_file() as db:
        case = db.execute("SELECT id, awb, with_person FROM cases WHERE rowid = ?", [number]).fetchone()
    if case is None:
        raise HTTPException(404, "No such case.")
    return case
