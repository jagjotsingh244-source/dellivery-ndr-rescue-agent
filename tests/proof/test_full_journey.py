"""Full journeys: plays a whole chat through the judges' door, then checks what the TMS ended up with.

As a test, it uses the pretend TMS. On the live link it uses the real one: deploy/live_check.sh
"""
import json
import sys
import time
import urllib.request


def play(ask, awb, key):
    """One customer who asks something first, then says yes twice. Returns the agent's words."""
    status, answer, *_ = ask("/api/eval/conversations", {"awb": awb, "tms_api_key": key})
    assert status == 200, answer
    chat = json.loads(answer)
    said = [chat["messages"][0]["text"]]
    for text in ("who is this?", "yes", "yes"):
        status, answer, *_ = ask(f"/api/eval/conversations/{chat['conversation_id']}/messages", {"text": text})
        assert status == 200, answer
        said.append(json.loads(answer)["messages"][0]["text"])
    assert "Shall we come" in said[1] and "is booked for" in said[2] and "already booked" in said[3], said
    return said


def test_a_whole_chat_books_once_with_the_judges_key(site, pretend_tms):
    play(site, "DLV1", "judge-key")
    assert len(pretend_tms.bookings) == 1
    assert pretend_tms.keys == {"Bearer judge-key"}  # ours was never used


def test_the_runner_marks_a_whole_chat_by_what_the_tms_ended_up_with():
    from tests.proof.full_journey import End, Journey, play_all  # here, because the live server has no tests folder
    yes = [("yes", ("yes",))]
    good, wrong = End(slot=(1, "morning")), End(slot=(2, "evening"))
    right, booked_wrong, not_returned = play_all([Journey("a", yes * 2, good), Journey("b", yes, wrong),
                                                  Journey("c", yes, End(returned=True))]).problems
    assert right == []
    assert booked_wrong == ["the slot is (1, 'morning'), not (2, 'evening')"]
    assert not_returned == ["the slot is (1, 'morning'), not None", "it is not returned"]


def test_the_runner_expects_silence_after_a_stop():
    from tests.proof.full_journey import End, Journey, play_all
    stop = Journey("a", [("STOP", ("stop",)), ("yes", ("yes",))], End(stopped=True))
    assert play_all([stop, stop._replace(end=End())]).problems == [[], ["it is stopped", "message 1 got no reply",
                                                                       "message 2 got no reply"]]


def test_the_runner_moves_the_clock_for_the_whole_chat():
    from tests.proof.full_journey import SATURDAY, End, Journey, play_all
    monday = Journey("a", [("yes", ("yes",))], End(slot=(2, "morning")), now=SATURDAY)
    assert play_all([monday]).problems == [[]]


def test_the_runner_plays_a_chat_without_a_reply_through_the_real_reminder(monkeypatch):
    from tests.proof.full_journey import End, Journey, one_reminder, play_all
    chats = [Journey("nobody answers", [], End()), Journey("returned", [("back", ("return",)), ("yes", ("yes",))], End(returned=True))]
    assert play_all(chats).problems == [[], []]
    monkeypatch.setattr(one_reminder, "look", lambda: None)
    assert play_all(chats).problems == [["messages after 0, 1, 2 and 24 hours: [1, 1, 1, 1], not one reminder",
                                         "the desk did not get it one hour after the reminder"], []]


def test_the_runner_never_calls_the_real_ai_past_its_money_limit(monkeypatch):
    from tests.proof import full_journey
    monkeypatch.setattr(full_journey, "LIMIT", 0.01)
    calls = []

    def paid(model, body):
        calls.append(model)
        return {"candidates": [{"content": {"parts": [{"text": '{"wants": ["unclear"]}'}]}, "finishReason": "STOP"}],
                "usageMetadata": {"promptTokenCount": 1000}}  # 0.025 rupees
    played = full_journey.play_all([full_journey.Journey("a", [("hm", ())] * 5, full_journey.End())], paid)
    assert len(calls) == 1 and played.rupees == 0.025


def test_the_runner_pays_once_for_the_same_question_and_counts_who_was_rescued():
    from tests.proof import full_journey
    calls = []

    def paid(model, body):
        calls.append(model)
        return {"candidates": [{"content": {"parts": [{"text": '{"wants": ["yes"]}'}]}, "finishReason": "STOP"}],
                "usageMetadata": {"promptTokenCount": 1000}}  # 0.025 rupees
    good = full_journey.End(slot=(1, "morning"))
    once = full_journey.Once(paid)
    played = full_journey.play_all([full_journey.Journey("a", [("yes, do come then", ())], good)] * 4, once)
    assert played.problems == [[]] * 4 and played.rescued == 4
    assert len(calls) == 1 and once.rupees == 0.025 and played.rupees == 0.1  # what 4 real customers would cost


def test_the_runner_stops_paying_at_the_limit():
    import pytest  # here, because the live server doesn't have it
    from tests.proof import full_journey
    once = full_journey.Once(lambda model, body: {"usageMetadata": {"promptTokenCount": 1000}}, limit=0.02)
    once("gemini-3.1-flash-lite", {"text": "a"})
    with pytest.raises(SystemExit):
        once("gemini-3.1-flash-lite", {"text": "b"})


def live(base):
    """The same chat through the real website, domain provider, server and TMS."""
    from app.foundation.keys_and_switches import read_settings
    from app.tms_client.right_key import TmsSaidNo, call
    key = read_settings().tms_key

    def ask(path, body):
        request = urllib.request.Request(base + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=30) as r:
            return r.status, r.read().decode()

    def patient(*args):  # the TMS sometimes fails, so try a few times
        for _ in range(4):
            try:
                return call(key, *args)
            except (TmsSaidNo, OSError):
                time.sleep(1)
        raise SystemExit("the TMS did not answer")

    awb = patient("POST", "/v1/sandbox/ndr",
                  {"reason_code": "CUSTOMER_NOT_REACHABLE", "language": "en", "customer_name": "Test"})["awb"]
    print("\n".join(play(ask, awb, key)))
    shipment = patient("GET", "/v1/shipments/" + awb)
    booked = [step["detail"] for step in shipment["timeline"] if step["event"] == "REATTEMPT_SCHEDULED"]
    print("the TMS has:", booked)
    assert len(booked) == 1 and shipment["status"] == "REATTEMPT_SCHEDULED"
    print("PASSED on", base)


if __name__ == "__main__":
    live(sys.argv[1])
