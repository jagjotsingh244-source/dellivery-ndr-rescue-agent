"""Web chat page: looks like WhatsApp. Each case has its own private link, /c/<case id>.

The page keeps nothing itself. It shows what our server saved, so a lost signal loses nothing.
"""
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, StringConstraints

from app.conversation import stages
from app.timeline.one_file import open_file
from app.tms_client.right_key import TmsSaidNo

PAGE = Path(__file__).with_suffix(".html").read_text(encoding="utf-8")
router = APIRouter()


class Message(BaseModel):
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]


@router.get("/c/{case_id}", response_class=HTMLResponse)
def page(case_id: str):
    _check(case_id)
    return PAGE


@router.get("/c/{case_id}/messages")
def messages(case_id: str):
    _check(case_id)
    with open_file() as db:
        return [dict(m) for m in db.execute("SELECT who, text, at FROM messages WHERE case_id = ? ORDER BY id", [case_id])]


@router.post("/c/{case_id}/messages")
def send(case_id: str, message: Message):
    """Answers only when the work is finished, so "booked" is never said too early."""
    _check(case_id)
    try:
        return {"messages": [{"text": text} for text in stages.reply(case_id, message.text)]}
    except (TmsSaidNo, OSError):  # OSError covers no answer and a lost connection
        raise HTTPException(503, "That didn't go through. Please send it again.") from None


def _check(case_id):
    with open_file() as db:
        if db.execute("SELECT 1 FROM cases WHERE id = ?", [case_id]).fetchone() is None:
            raise HTTPException(404, "This chat link is not valid.")
