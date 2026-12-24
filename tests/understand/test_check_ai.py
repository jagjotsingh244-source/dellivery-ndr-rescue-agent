"""Check the AI's answer: only known values get through, one more try, then a person. No real AI is used here."""
import json
from datetime import date

import pytest

from app.understand import check_ai
from app.understand.check_ai import Busy, NotUsable, Slow, checked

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


def test_a_slow_answer_gets_one_more_try_than_a_wrong_one():
    """On 24 December Google was too slow twice in a row, and a customer who wanted the parcel got no reply."""
    assert checked(ai(Slow(), Slow(), GOOD), TODAY).slot == "evening"
    assert checked(ai(Slow(), Slow(), Slow(), GOOD), TODAY) is None and ai.asked == 3


def test_when_google_is_busy_we_wait_longer_each_time_and_try_again(monkeypatch):
    """Asking again at once is refused again. That happened when we played three tests at the same time."""
    waits = []
    monkeypatch.setattr(check_ai, "sleep", waits.append)
    assert checked(ai(Busy(), Busy(), Busy(), GOOD), TODAY).slot == "evening"
    assert waits == [1, 2, 4]


def test_google_stays_busy_so_a_person_takes_over(monkeypatch):
    waits = []
    monkeypatch.setattr(check_ai, "sleep", waits.append)
    assert checked(ai(*[Busy()] * 4), TODAY) is None
    assert ai.asked == 4 and sum(waits) < 10  # a customer is waiting


def test_busy_does_not_use_up_the_second_try_for_a_bad_answer(monkeypatch):
    monkeypatch.setattr(check_ai, "sleep", lambda _: None)
    assert checked(ai(Busy(), "Sure!", GOOD), TODAY).slot == "evening"
