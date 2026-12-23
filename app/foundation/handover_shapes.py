"""Handover shapes: the exact fields one box passes to another.

A wrong, missing or extra field raises an error at the handover, before it can reach the TMS.
The names match the TMS, so nothing needs translating on the way.
"""
from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

Text = Annotated[str, Field(min_length=1)]
Slot = Literal["morning", "afternoon", "evening"]
Language = Literal["en", "hinglish", "hi", "ta"]
Reason = Literal["ADDRESS_ISSUE", "CUSTOMER_NOT_REACHABLE", "CUSTOMER_REFUSED",
                 "FUTURE_DELIVERY_REQUESTED", "COD_NOT_READY"]
Box = Literal["channels", "intake", "conversation", "understand", "decide",
              "write_back", "tms_client", "timeline", "ops_console"]


class Shape(BaseModel):
    # strict: never guess a type. forbid: no unknown fields. frozen: nothing changes on the way.
    model_config = ConfigDict(strict=True, extra="forbid", frozen=True)


class Case(Shape):
    """Intake to Conversation: one failed delivery. awb is the shipment number."""
    id: Text
    awb: Text
    brand: Text
    reason: Reason
    language: Language


class Facts(Shape):
    """Understand to Conversation: what the customer said."""
    want: Literal["yes", "unclear"]


class Booking(Shape):
    """Conversation to Write-back: one confirmed decision."""
    awb: Text
    day: date
    slot: Slot


class Address(Shape):
    """Conversation to Write-back: a corrected address the customer has confirmed."""
    awb: Text
    line1: Text
    landmark: Text
    city: Text
    pincode: Text


class Stop(Shape):
    """Conversation to Write-back: the customer wants no more messages."""
    awb: Text


class Result(Shape):
    """Write-back to Conversation: done, or the reason a person has to look at it."""
    done: bool
    reason: Text | None = None


class Event(Shape):
    """Every box to Timeline: one step."""
    awb: Text
    box: Box
    what: Text
    why: Text
