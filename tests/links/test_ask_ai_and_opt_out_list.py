"""Ask the AI + STOP list: a STOP in any other wording counts as much as the word STOP."""
import json

from app.conversation import stages
from app.intake.open_case import open_case
from app.timeline.one_file import open_file


def test_stop_in_other_words_stops_everything(tms, monkeypatch):
    words = json.dumps({"wants": ["stop"]})
    monkeypatch.setattr(stages.understand, "send", lambda *_: {
        "candidates": [{"content": {"parts": [{"text": words}]}, "finishReason": "STOP"}]})
    with open_file() as db:
        case = open_case(db, tms.failures[0]).id
    stages.start(case)
    assert stages.reply(case, "Mujhe message mat bhejo") == []
    with open_file() as db:
        assert db.execute("SELECT COUNT(*) FROM stop_list").fetchone()[0] == 1
    assert tms.shipments["DLV1"]["opted_out"] is True

    def never(*_):
        raise AssertionError("after a STOP, the AI is not asked and not paid either")
    monkeypatch.setattr(stages.understand, "send", never)
    assert stages.reply(case, "hello?") == [] and tms.bookings == []
