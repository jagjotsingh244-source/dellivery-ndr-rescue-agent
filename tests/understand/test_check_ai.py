"""Check the AI's answer: only known values get through, one more try, then a person. No real AI is used here."""
import json
from datetime import date

import pytest

from app.understand.check_ai import NotUsable, checked

TODAY = date(2026, 12, 23)
GOOD = {"wants": ["new_slot", "discount"], "day": "2026-12-24", "slot": "evening"}


def ai(*answers):
    """A pretend AI that gives these answers, one for each time we ask."""
    left = list(answers)

    def ask():
        ai.asked += 1
        answer = left.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer if isinstance(answer, str) else json.dumps(answer)
    ai.asked = 0
    return ask


def test_a_good_answer_gets_through():
    facts = checked(ai(GOOD), TODAY)
    assert (facts.wants, facts.day, facts.slot) == (("new_slot", "discount"), date(2026, 12, 24), "evening")
    assert ai.asked == 1


@pytest.mark.parametrize("change", [
    {"slot": "midnight"},              # "deliver at midnight on Sunday"
    {"wants": ["refund the customer"]},
    {"wants": []},
    {"wants": "yes"},
    {"day": "tomorrow"},
    {"day": "2026-12-22"},             # already over
    {"day": "2026-02-30"},             # no such day
    {"promise": "20% off"},            # a field nobody asked for
])
def test_a_bad_answer_is_refused_and_we_ask_once_more(change):
    assert checked(ai({**GOOD, **change}, GOOD), TODAY).slot == "evening"
    assert checked(ai({**GOOD, **change}, {**GOOD, **change}), TODAY) is None
    assert ai.asked == 2


@pytest.mark.parametrize("answer", ["", "Sure! Tomorrow evening.", "[]", "null", '{"wants": ["yes"', NotUsable("too slow")])
def test_no_usable_answer_twice_means_a_person_takes_over(answer):
    assert checked(ai(answer, answer), TODAY) is None
    assert checked(ai(answer, {"wants": ["yes"]}), TODAY).wants == ("yes",)


def test_a_mistake_in_our_own_code_is_not_hidden():
    with pytest.raises(ZeroDivisionError):
        checked(ai(ZeroDivisionError()), TODAY)


def test_what_the_ai_said_never_reaches_the_logs(caplog):
    checked(ai("Riya wants it", {**GOOD, "slot": "Riya"}), TODAY)
    assert "Riya" not in caplog.text and "ValidationError" in caplog.text
