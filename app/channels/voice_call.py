"""Voice call: a call inside the browser, for a customer who ignored the reminder.

The browser speaks and listens. What it heard goes through the same chat as a typed message, so a misheard time is
repeated in the next question, and only a yes books it. The browser's maker may get the sound, so the call never asks
for an address and never says one: that part goes on in the chat.
"""
import re
from datetime import datetime, timedelta
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from app.channels import one_at_a_time
from app.channels.web_chat import Message
from app.conversation import hand_over
from app.conversation.one_reminder import DAY_ENDS, DAY_STARTS, SILENT
from app.conversation.read_back import find, question_of
from app.decide.replies import say
from app.foundation import india_clock
from app.timeline import opt_out_list
from app.timeline.one_file import open_file

PAGE = Path(__file__).with_suffix(".html").read_text(encoding="utf-8")
RING_AFTER = timedelta(minutes=30)  # after the reminder. The desk gets the case after an hour, so the call comes before it
ABOUT_ADDRESS = {"address", "house", "landmark", "pincode", "right_address", "confirm_address", "pincode_or_return"}
VOICES = {"en": "en-IN", "hinglish": "hi-IN", "hi": "hi-IN", "ta": "ta-IN"}
LINK = re.compile(r"[^.!?।]*https?://\S+")
router = APIRouter()


class Heard(BaseModel):
    text: Message.model_fields["text"].annotation | None = None  # nothing yet: the call has just started


@router.get("/c/{case_id}/call", response_class=HTMLResponse)
def page(case_id: str):
    _check(case_id)
    return PAGE


@router.get("/c/{case_id}/ring")
def ring(case_id: str):
    _check(case_id)
    return {"ring": rings(case_id)}


@router.post("/c/{case_id}/call")
def call(case_id: str, heard: Heard):
    _check(case_id)
    return talk(case_id, heard.text)


def rings(case_id):
    """Only after a reminder that got no reply, by day, and never after a STOP or while a person has the chat."""
    now = india_clock.now()
    with open_file() as db:
        silent = db.execute(SILENT + " AND cases.id = ?", [case_id]).fetchone()
        case = find(db, case_id)
        answered = db.execute("SELECT 1 FROM messages WHERE case_id = ? AND who = 'customer' AND at >= ?",
                              [case_id, (case["reminded_at"] or "")[:19]]).fetchone()
        return bool(silent and case["reminded_at"] and not answered and case["stage"] != "returned"
                    and now - datetime.fromisoformat(case["reminded_at"]) >= RING_AFTER
                    and DAY_STARTS <= now.hour < DAY_ENDS and question_of(case) not in ABOUT_ADDRESS
                    and not opt_out_list.stopped(db, case_id))


def talk(case_id, heard=None):
    """What to say now, and whether to listen for an answer. Not listening means the call ends."""
    replies = one_at_a_time.reply(case_id, heard) if heard else None
    with open_file() as db:
        case = find(db, case_id)
        voice = VOICES[case["language"]]
        if opt_out_list.stopped(db, case_id):
            return {"say": "", "listen": False, "voice": voice}
        if replies is None:
            last = db.execute("SELECT text FROM messages WHERE case_id = ? AND who = 'agent' ORDER BY id DESC LIMIT 1", [case_id]).fetchone()
            replies = [last["text"]] if last else []
        if not replies or question_of(case) in ABOUT_ADDRESS or hand_over.a_person_has(db, case_id):
            return {"say": say("call_in_chat", case["language"]), "listen": False, "voice": voice}
        words = LINK.sub(" " + say("call_link", case["language"]), " ".join(replies)).strip()
        return {"say": words, "listen": case["stage"] in ("asked", "offered", "upset"), "voice": voice}


def _check(case_id):
    with open_file() as db:
        if db.execute("SELECT 1 FROM cases WHERE id = ?", [case_id]).fetchone() is None:
            raise HTTPException(404, "This chat link is not valid.")
