"""Judges' test door: the two endpoints their script calls, in the exact format they asked for."""
import json

import pytest

from app.timeline.one_file import open_file

DOOR = "/api/eval/conversations"
START = {"awb": "DLV1", "tms_api_key": "judge-key"}


def test_the_exact_format(site):
    status, answer, _ = site(DOOR, START)
    started = json.loads(answer)
    assert status == 200 and set(started) == {"conversation_id", "messages"}
    assert [set(m) for m in started["messages"]] == [{"text"}]
    status, answer, _ = site(f"{DOOR}/{started['conversation_id']}/messages", {"text": "yes"})
    replied = json.loads(answer)
    assert status == 200 and set(replied) == {"messages"} and [set(m) for m in replied["messages"]] == [{"text"}]


def test_it_never_says_booked_before_the_tms_has(site, pretend_tms):
    chat = json.loads(site(DOOR, START)[1])["conversation_id"]
    pretend_tms.down = True
    status, answer, _ = site(f"{DOOR}/{chat}/messages", {"text": "yes"})
    assert status == 200 and "couldn't confirm" in answer and "booked" not in answer


@pytest.mark.parametrize("path, body, status", [
    (DOOR, {**START, "awb": "NOSUCH"}, 404),
    (DOOR + "/nobody/messages", {"text": "yes"}, 404),
    (DOOR, {"tms_api_key": "judge-key"}, 422),
    (DOOR, {**START, "tms_api_key": "judge key\n"}, 401),
])
def test_a_bad_request_gets_a_clear_no_and_never_shows_the_key(site, path, body, status):
    got, answer, _ = site(path, body)
    assert got == status and "judge" not in answer


def test_the_judges_key_is_not_in_the_timeline(site):
    site(DOOR, START)
    with open_file() as db:
        assert "judge-key" not in str([tuple(e) for e in db.execute("SELECT * FROM events")])


def test_a_key_the_tms_refuses_is_a_401(site, monkeypatch):
    from app.tms_client import right_key
    from app.tms_client.right_key import TmsSaidNo

    def refuse(*args, **kwargs):
        raise TmsSaidNo(401, {"error": {"code": "UNAUTHORIZED", "message": "Missing or invalid API key"}})
    monkeypatch.setattr(right_key, "call", refuse)
    assert site(DOOR, START)[0] == 401
