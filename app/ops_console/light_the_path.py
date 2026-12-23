"""Light up the path: which boxes of our map a real case went through, and what each one did last.

A box is lit only by what is saved: a step with its name, a customer message (Channels) or a ticket we sent (TMS client).
So the picture can't show something that didn't happen.
"""
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import HTMLResponse

from app.ops_console.live_list import WHY
from app.timeline import event_log
from app.timeline.one_file import open_file

PAGE = Path(__file__).with_suffix(".html").read_text(encoding="utf-8")
router = APIRouter()

# In the order of the map's first picture. Timeline is not here: it holds the steps of all the others.
BOXES = [("intake", "Intake"), ("channels", "Channels"), ("conversation", "Conversation"), ("understand", "Understand"),
         ("decide", "Decide"), ("write_back", "Write-back"), ("tms_client", "TMS client")]


@router.get("/desk/{number}/path", response_class=HTMLResponse)
def page(number: int):
    answer(number)
    return PAGE


@router.get("/desk/{number}/path/boxes")
def answer(number: int):
    with open_file() as db:
        found = path(db, number)
    if found is None:
        raise HTTPException(404, "No such case.")
    return found


def path(db, number):
    case = db.execute("SELECT id, awb, brand, opened_at FROM cases WHERE rowid = ?", [number]).fetchone()
    if case is None:
        return None
    opened = case["opened_at"][:19]  # whole seconds, like the steps. Older steps belong to an earlier case of this parcel
    steps = [step for step in event_log.steps(db, case["awb"]) if step["at"] >= opened]
    did = {box: [f"{step['what']}: {WHY.get(step['why'], step['why'])}" for step in steps if step["box"] == box] for box, _ in BOXES}
    did["tms_client"] += [f"{step['what']}" for step in steps if step["box"] == "write_back" and step["what"].startswith("sending ")]
    heard = db.execute("SELECT COUNT(*) FROM messages WHERE case_id = ? AND who = 'customer'", [case["id"]]).fetchone()[0]
    did["channels"] += ["a message from the customer"] * heard
    return {"awb": case["awb"], "brand": case["brand"],
            "boxes": [{"box": box, "title": title, "steps": len(did[box]), "last": did[box][-1] if did[box] else None}
                      for box, title in BOXES]}
