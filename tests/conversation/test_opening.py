"""Opening message: one for each failure reason. It says what the courier reported, asks, and names the STOP word."""
from typing import get_args

import pytest

from app.conversation.opening import first_question, message
from app.decide.replies import SENTENCES, say
from app.foundation.handover_shapes import Language, Reason


def first(reason, language="en"):
    question = say("ask_" + first_question(reason), language, when="WHEN")
    return message(reason, language, "Plum", question)


@pytest.mark.parametrize("language", get_args(Language))
def test_every_reason_has_its_own_message_in_every_language(language):
    assert len({first(reason, language) for reason in get_args(Reason)}) == 5


@pytest.mark.parametrize("language", get_args(Language))
@pytest.mark.parametrize("reason", get_args(Reason))
def test_each_one_names_the_brand_asks_something_and_ends_with_stop(reason, language):
    text = first(reason, language)
    assert "Plum" in text and "?" in text and text.endswith(SENTENCES["send_stop"][language])


@pytest.mark.parametrize("reason", get_args(Reason))
def test_the_reason_is_what_the_courier_says_and_not_a_fact(reason):
    assert "The courier says" in first(reason)


@pytest.mark.parametrize("reason, asks", [
    ("ADDRESS_ISSUE", "house number, a landmark and the pincode"), ("COD_NOT_READY", "pay online"),
    ("CUSTOMER_REFUSED", "still want"), ("CUSTOMER_NOT_REACHABLE", "Shall we come WHEN"),
    ("FUTURE_DELIVERY_REQUESTED", "Shall we come WHEN")])
def test_it_asks_what_fits_the_reason(reason, asks):
    assert asks in first(reason)
