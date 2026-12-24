"""New test shipment: the front page. One button makes a fresh failed delivery, in the language and for the reason the judge picks.

The TMS makes the parcel, not us. If it is down, the page says so and tries again until it is back.
"""
import time
import uuid
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
from pydantic import BaseModel

from app.conversation import stages
from app.foundation.handover_shapes import Language, Reason
from app.foundation.keys_and_switches import read_settings
from app.intake import open_case
from app.timeline.one_file import open_file
from app.tms_client.clear_errors import reason as why
from app.tms_client.retry import call
from app.tms_client.right_key import TmsSaidNo

ONE_TRY = 5  # seconds. Then the page tells the judge that the TMS is down, and asks again
PAGE = Path(__file__).with_suffix(".html").read_text(encoding="utf-8")
router = APIRouter()


class Choice(BaseModel):
    language: Language = "en"
    reason: Reason = "CUSTOMER_NOT_REACHABLE"


@router.get("/", response_class=HTMLResponse)
def page():
    return PAGE


@router.get("/test-chat/{case_id}")
def number(case_id: str):
    """The desk's number of a test chat, so the front page can show the agent's steps next to it. Real chats stay private."""
    with open_file() as db:
        case = db.execute("SELECT rowid AS number FROM cases WHERE id = ? AND test IS NOT NULL", [case_id]).fetchone()
    if case is None:
        raise HTTPException(404, "No such test chat.")
    return {"number": case["number"]}


@router.post("/test-chat")
def test_chat(choice: Choice):
    try:
        return RedirectResponse(f"/c/{make(choice)}", status_code=303)
    except (TmsSaidNo, OSError) as problem:
        if why(problem) == "no_answer":
            raise HTTPException(503, "The TMS is down right now.") from None
        raise HTTPException(502, "The TMS refused to make a test parcel.") from None


def make(choice):
    """Makes the parcel, opens its case the normal way and sends the first message. Gives back the chat."""
    # The TMS's own parcels have only en, hi and ta. So we ask for Hindi, and open the chat in Hinglish ourselves.
    ask = {"reason_code": choice.reason, "language": "hi" if choice.language == "hinglish" else choice.language, "customer_name": "Test"}
    failed = call(read_settings().tms_key, "POST", "/v1/sandbox/ndr", ask, str(uuid.uuid4()), give_up_at=time.monotonic() + ONE_TRY)
    failed["customer"]["preferred_language"] = choice.language
    with open_file() as db:
        case = open_case.open_case(db, failed, test=True)
    stages.start(case.id)
    return case.id
