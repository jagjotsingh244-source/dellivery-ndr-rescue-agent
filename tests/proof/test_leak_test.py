"""Leak test: plays chats full of private details, then searches everything the AI got, we saved, or we logged.

It is the smoke alarm for the hider. It searches in its own simple way, not with the hider's code, so a mistake
there can't fool it. If it finds something, the checks fail and the new code must not go live. All details are made up.
"""
import json
import logging
import re

import pytest

from app.conversation import stages
from app.timeline import mask_saved
from app.understand.hide_personal_data import hide

PHONE = "0123456789"  # no mobile number in India starts with 0
PRIVATE = ["riya", "kapoor", "rose", "sunflower", "temple gate", "400013", "123456", "one two three four"]
CHAT = [
    f"Hi, Riya Kapoor here. Call me on {PHONE[:5]} {PHONE[5:]}",
    f"+91-{PHONE} is my number, kal shaam ko aana",
    "zero one two three four five six seven eight nine",
    "The address is wrong. It is Flat 12, Rose Apartments, near Temple Gate, pincode 400013",
    "RIYA KAPOOR, 7 sunflower road, mumbai",
    "मेरा नाम Riya है, नंबर ०१२३४५६७८९",
    "yes",
]


def leaks(text):
    """Every private detail that is still there, however it is spaced or written."""
    text = "".join(str(int(c)) if c.isdecimal() else c for c in text).lower()
    joined = re.sub(r"(?<=\d)[\s.+-]+(?=\d)", "", text)
    return [detail for detail in PRIVATE if detail in text or detail in joined]


@pytest.fixture
def play(site, pretend_tms, monkeypatch, tmp_path, caplog, capfd):
    """Plays the chat, and returns all the text that ended up with the AI, in our file and in the logs."""
    caplog.set_level(logging.DEBUG)
    pretend_tms.failures[0]["customer"].update(name="Riya Kapoor", phone=PHONE)
    pretend_tms.failures[0]["address"].update(line1="7 Sunflower Road")

    def run(door):
        ai_got, google = [], stages.understand.send
        monkeypatch.setattr(stages.understand, "send", lambda model, body: ai_got.append(json.dumps(body, ensure_ascii=False))
                            or google(model, body))
        if door == "judges":
            chat = json.loads(site("/api/eval/conversations", {"awb": "DLV1", "tms_api_key": "judge-key"})[1])["conversation_id"]
            path = f"/api/eval/conversations/{chat}/messages"
        else:
            from app.intake.timer import look
            look()  # finds the failed delivery and opens the chat
            from app.timeline.one_file import open_file
            with open_file() as db:
                path = f"/c/{db.execute('SELECT id FROM cases').fetchone()['id']}/messages"
        for text in CHAT:
            assert site(path, {"text": text})[0] == 200
        site(path, {"text": "STOP"})
        site(path, {"text": CHAT[0]})  # also after a STOP
        assert len(ai_got) == len(CHAT)
        out, err = capfd.readouterr()
        saved = "\n".join(file.read_bytes().decode(errors="ignore") for file in tmp_path.glob("records.db*"))
        return {"the AI": "\n".join(ai_got), "our file": saved, "the logs": caplog.text + out + err}
    return run


@pytest.mark.parametrize("door", ["judges", "our own"])
def test_nothing_private_reaches_the_ai_our_file_or_the_logs(play, door):
    assert {place: leaks(text) for place, text in play(door).items()} == {"the AI": [], "our file": [], "the logs": []}


def test_the_alarm_rings_when_the_hider_is_broken(play, monkeypatch):
    monkeypatch.setattr(mask_saved, "hide", lambda text, failed: text)
    found = {place: leaks(text) for place, text in play("judges").items()}
    assert set(found["the AI"]) == set(found["our file"]) == set(PRIVATE)


def test_the_alarm_rings_when_the_hider_forgets_only_names(play, monkeypatch):
    monkeypatch.setattr(mask_saved, "hide", lambda text, failed: hide(text, {**failed, "customer": {}}))
    assert {"riya", "kapoor"} <= set(leaks(play("judges")["our file"]))
