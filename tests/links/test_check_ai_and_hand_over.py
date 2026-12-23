"""Check the AI's answer + Hand over: when the answer can't be used we never guess. We stay silent and a person reads it."""
import json

from app.conversation import hand_over, stages
from app.timeline.one_file import open_file
from tests.write_back.save_first import writes


def test_an_answer_that_makes_no_sense_puts_the_chat_on_the_desks_list(tms, monkeypatch):
    from app.intake.open_case import open_case
    with open_file() as db:
        case = open_case(db, tms.failures[0]).id
    stages.start(case)
    midnight = json.dumps({"wants": ["yes"], "slot": "midnight"})
    monkeypatch.setattr(stages.understand, "send", lambda *_: {"candidates": [
        {"content": {"parts": [{"text": midnight}]}, "finishReason": "STOP"}]})
    assert stages.reply(case, "yes, at midnight") == [] and writes() == []
    with open_file() as db:
        assert hand_over.waiting(db) == {case: "nobody has read their last message: the AI gave no usable answer"}


def test_so_does_the_daily_limit(tms, monkeypatch):
    from app.intake.open_case import open_case
    monkeypatch.setenv("AI_DAILY_RUPEES", "0")
    with open_file() as db:
        case = open_case(db, tms.failures[0]).id
    stages.start(case)
    assert stages.reply(case, "please come then") == []
    with open_file() as db:
        assert hand_over.waiting(db) == {case: "nobody has read their last message: today's AI limit is reached"}
