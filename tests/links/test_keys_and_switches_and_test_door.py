"""Keys and switches + Judges' test door: the switch opens and closes the door."""
START = {"awb": "DLV1", "tms_api_key": "judge-key"}


def test_the_switch_closes_the_door(site, monkeypatch):
    assert site("/api/eval/conversations", START)[0] == 200
    monkeypatch.setenv("TEST_DOOR", "off")
    assert site("/api/eval/conversations", START)[0] == 404
    assert site("/api/eval/conversations/any/messages", {"text": "yes"})[0] == 404
