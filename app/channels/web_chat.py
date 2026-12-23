"""Web chat page: looks like WhatsApp. Each case has its own private link, /c/<case id>.

The page keeps nothing itself. It shows what our server saved, so a lost signal loses nothing.
"""
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, StringConstraints

from app.channels import one_at_a_time
from app.conversation.read_back import for_customer
from app.timeline.one_file import open_file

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
        saved = [dict(m) for m in db.execute("SELECT who, text, at FROM messages WHERE case_id = ? ORDER BY id", [case_id])]
    if saved and saved[-1]["who"] == "agent":  # it may be the question about their new address, which we save covered
        saved[-1]["text"] = for_customer(case_id, saved[-1]["text"])
    return saved


@router.post("/c/{case_id}/messages")
def send(case_id: str, message: Message):
    """Answers only when the work is finished, so "booked" is never said too early."""
    _check(case_id)
    return {"messages": [{"text": text} for text in one_at_a_time.reply(case_id, message.text)]}


def _check(case_id):
    with open_file() as db:
        if db.execute("SELECT 1 FROM cases WHERE id = ?", [case_id]).fetchone() is None:
            raise HTTPException(404, "This chat link is not valid.")
