"""Pincode check + 30 calls a minute: every check uses a call, so the same pincode is asked only once."""
from app.decide import pincode_first
from app.tms_client import speed_limit


def test_the_same_pincode_uses_one_call_and_every_key_has_its_own(tms):
    assert [pincode_first.served("our-key", "560034") for _ in range(5)] == [True] * 5
    assert [pincode_first.served("our-key", "999999") for _ in range(5)] == [False] * 5
    assert len(speed_limit._sent["our-key"]) == 2
    assert pincode_first.served("judge-key", "560034") and len(speed_limit._sent["judge-key"]) == 1


def test_when_no_call_is_free_the_pincode_is_not_blamed(tms, monkeypatch):
    monkeypatch.setattr(speed_limit, "LIVE", 1)
    assert pincode_first.served("our-key", "560034") is True
    assert pincode_first.served("our-key", "400013") is None
    monkeypatch.setattr(speed_limit, "LIVE", 30)
    assert pincode_first.served("our-key", "400013") is True  # "no answer" was not remembered
