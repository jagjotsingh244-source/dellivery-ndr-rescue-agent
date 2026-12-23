"""Handover shapes + Check the AI's answer: the AI's answer must fit the same shape every box uses."""
import json
from datetime import date, datetime
from typing import get_args

import pytest

from app.decide.dates_slots import why_not
from app.foundation import india_clock
from app.foundation.handover_shapes import Facts, Slot, Want
from app.understand.check_ai import checked


@pytest.mark.parametrize("want", get_args(Want))
def test_every_known_wish_gets_through_as_facts(want):
    assert checked(lambda: json.dumps({"wants": [want]}), date(2026, 12, 23)) == Facts(wants=(want,))


@pytest.mark.parametrize("slot", get_args(Slot))
def test_a_slot_that_fits_still_has_to_be_allowed(slot):
    """The shape says "a real slot". Only Decide says "yes, we can come then"."""
    facts = checked(lambda: json.dumps({"wants": ["new_slot"], "day": "2026-12-27", "slot": slot}), date(2026, 12, 24))
    assert why_not(facts.day, facts.slot, datetime(2026, 12, 24, 8, tzinfo=india_clock.INDIA)) == "sunday"
