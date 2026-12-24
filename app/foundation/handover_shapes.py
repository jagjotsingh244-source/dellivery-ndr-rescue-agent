"""Handover shapes: the exact fields one box passes to another.

A wrong, missing or extra field raises an error at the handover, before it can reach the TMS.
The names match the TMS, so nothing needs translating on the way.
"""
from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

Text = Annotated[str, Field(min_length=1)]
Slot = Literal["morning", "afternoon", "evening"]
# Everything a customer can want. One message can hold more than one, such as a new slot and a discount.
Want = Literal["yes", "no", "still_wants", "new_slot", "new_address", "prepaid", "return", "never_ordered",
               "stop", "person", "discount", "abuse", "what_parcel", "off_topic", "unclear",
               "what_time", "complaint", "thanks", "not_sure", "far_day", "keep_cash", "address_ok",
               "how_to_pay", "special_wish", "our_rules", "change_later", "ask_brand", "night"]
# These get a sentence back, but they are no request: they never change what we do in the TMS.
REMARKS = {"what_time", "complaint", "thanks", "not_sure", "far_day", "keep_cash", "address_ok", "how_to_pay", "special_wish",
           "our_rules", "change_later", "ask_brand", "night"}
Language = Literal["en", "hinglish", "hi", "ta"]
Reason = Literal["ADDRESS_ISSUE", "CUSTOMER_NOT_REACHABLE", "CUSTOMER_REFUSED",
                 "FUTURE_DELIVERY_REQUESTED", "COD_NOT_READY"]
Question = Literal["slot", "address", "pay_online", "want_it", "return",
                   "house", "landmark", "pincode", "right_address", "confirm_address", "pincode_or_return"]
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
    wants: Annotated[tuple[Want, ...], Field(min_length=1)]
    day: date | None = None
    slot: Slot | None = None
    bad_day: date | None = None      # "not on Saturday"
    bad_slots: tuple[Slot, ...] = ()  # "morning is bad"


class Step(Shape):
    """Decide to Conversation: the next step. Something to do in the TMS, or a question to ask, or neither."""
    do: Literal["new_address", "prepaid", "return"] | None = None
    ask: Question | None = None
    lead: Text | None = None  # the name of the sentence that comes first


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


class Prepaid(Shape):
    """Conversation to Write-back: the customer wants to pay online instead of cash."""
    awb: Text


class Return(Shape):
    """Conversation to Write-back: the customer said yes to sending the parcel back."""
    awb: Text


class Stop(Shape):
    """Conversation to Write-back: the customer wants no more messages."""
    awb: Text


class Result(Shape):
    """Write-back to Conversation: done, or the reason a person has to look at it."""
    done: bool
    reason: Text | None = None
    link: Text | None = None  # the TMS's own payment link, after a switch to prepaid


class Event(Shape):
    """Every box to Timeline: one step."""
    awb: Text
    box: Box
    what: Text
    why: Text
