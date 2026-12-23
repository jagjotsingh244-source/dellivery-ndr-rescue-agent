"""Keys and switches: read once at the start, refuse to start if one is missing, never show the key."""
import dataclasses

import pytest

from app.foundation.keys_and_switches import read_settings

GOOD = {"TMS_API_KEY": "secret-123", "TEST_DOOR": "on"}


def test_reads_the_key_and_the_switch():
    assert read_settings(GOOD).tms_key == "secret-123"
    assert read_settings(GOOD).test_door_open is True
    assert read_settings({**GOOD, "TEST_DOOR": "off"}).test_door_open is False


@pytest.mark.parametrize("key", [None, "", "   "])
def test_refuses_to_start_without_the_key(key):
    env = {"TEST_DOOR": "on"} if key is None else {**GOOD, "TMS_API_KEY": key}
    with pytest.raises(SystemExit, match="TMS key is missing"):
        read_settings(env)


@pytest.mark.parametrize("switch", ["", "yes", "onn"])
def test_refuses_to_guess_the_switch(switch):
    with pytest.raises(SystemExit, match="TEST_DOOR must be on or off"):
        read_settings({**GOOD, "TEST_DOOR": switch})


def test_the_key_is_never_shown_and_never_changed():
    settings = read_settings(GOOD)
    assert "secret-123" not in f"{settings} {settings!r}"
    with pytest.raises(dataclasses.FrozenInstanceError):
        settings.tms_key = "other"


def test_the_shared_test_phone_is_never_shown():
    settings = read_settings({**GOOD, "SHARED_TEST_PHONE": "+91 00000 00001"})
    assert settings.shared_test_phone == "0000000001"
    assert "0000000001" not in f"{settings} {settings!r}"
    assert read_settings(GOOD).shared_test_phone == ""


def test_the_timer_is_on_unless_we_say_off():
    assert read_settings(GOOD).timer_on is True
    assert read_settings({**GOOD, "TIMER": "off"}).timer_on is False
    with pytest.raises(SystemExit, match="TIMER must be on or off"):
        read_settings({**GOOD, "TIMER": "maybe"})
