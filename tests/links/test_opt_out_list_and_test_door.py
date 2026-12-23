"""STOP list + Judges' test door: a STOP blocks the phone, but not the one phone that all fresh test shipments share."""
import json

DOOR = "/api/eval/conversations"


def start(site, awb, key="judge-key"):
    status, answer, _ = site(DOOR, {"awb": awb, "tms_api_key": key})
    assert status == 200
    return json.loads(answer)


def say(site, chat, text):
    status, answer, _ = site(f"{DOOR}/{chat['conversation_id']}/messages", {"text": text})
    assert status == 200
    return json.loads(answer)["messages"]


def test_a_stop_blocks_the_same_phone_in_the_judges_tests_too(site, pretend_tms):
    for awb, phone in (("DLV2", "0000000001"), ("DLV3", "0000000002")):
        pretend_tms.add(awb)["customer"]["phone"] = phone  # made up
    pretend_tms.failures[0]["customer"]["phone"] = "0000000001"
    say(site, start(site, "DLV1"), "STOP")
    assert start(site, "DLV2")["messages"] == []
    assert len(start(site, "DLV3")["messages"]) == 1
    assert len(start(site, "DLV2", key="another-judge")["messages"]) == 1  # everyone gets a copy of the same customers


def test_a_stop_from_the_shared_test_phone_does_not_block_the_next_test(site, pretend_tms, monkeypatch):
    monkeypatch.setenv("SHARED_TEST_PHONE", "0000000001")
    pretend_tms.add("DLV2")
    for failed in pretend_tms.failures:
        failed["customer"]["phone"] = "0000000001"  # made up, and the same for all
    first = start(site, "DLV1")
    assert say(site, first, "STOP") == [] and say(site, first, "hello?") == []
    assert pretend_tms.shipments["DLV1"]["opted_out"]

    second = start(site, "DLV2")
    assert len(second["messages"]) == 1
    assert "is booked for" in say(site, second, "yes")[0]["text"]


def test_the_same_shipment_stays_blocked_but_only_for_that_judge(site, pretend_tms):
    say(site, start(site, "DLV1"), "stop")
    assert start(site, "DLV1")["messages"] == []
    assert len(start(site, "DLV1", key="another-judge")["messages"]) == 1  # their TMS is another one
