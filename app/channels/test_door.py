"""Judges' test door: the two endpoints their script calls, in the exact format they asked for.

The key they send is used for that one chat, and is never shown or logged.
"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.channels.web_chat import Message
from app.conversation import stages
from app.foundation.keys_and_switches import read_settings
from app.intake.open_case import NoSuchShipment, open_case, read_failed_delivery
from app.timeline.one_file import open_file
from app.tms_client.clear_errors import reason
from app.tms_client.right_key import TmsSaidNo


def door_is_open():
    if not read_settings().test_door_open:
        raise HTTPException(404)  # closed: as if there were no door


router = APIRouter(prefix="/api/eval/conversations", dependencies=[Depends(door_is_open)])
NO_ANSWER = HTTPException(503, "The TMS did not answer. Please try again.")


class Start(BaseModel):
    awb: str
    tms_api_key: str


@router.post("")
def start(request: Start):
    try:
        failed = read_failed_delivery(request.awb, request.tms_api_key)
    except NoSuchShipment:
        raise HTTPException(404, "No failed delivery with this shipment number.") from None
    except ValueError:  # the key has a space or a strange character in it
        raise HTTPException(401, "This TMS key does not work.") from None
    except TmsSaidNo as no:
        raise (HTTPException(401, "This TMS key does not work.") if reason(no) == "key_not_working" else NO_ANSWER) from None
    except OSError:
        raise NO_ANSWER from None
    with open_file() as db:
        case = open_case(db, failed, judge_key=request.tms_api_key)
    return {"conversation_id": case.id, "messages": _texts(stages.start(case.id))}


@router.post("/{conversation_id}/messages")
def message(conversation_id: str, message: Message):
    """Answers only when the TMS has the booking, because their script checks the TMS right after."""
    try:
        return {"messages": _texts(stages.reply(conversation_id, message.text))}
    except LookupError:
        raise HTTPException(404, "No such conversation.") from None
    except (TmsSaidNo, OSError):
        raise NO_ANSWER from None


def _texts(replies):
    return [{"text": text} for text in replies]
