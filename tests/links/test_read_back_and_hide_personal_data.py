"""Read back + Hide personal data: our own read-back holds the address too, so what we save is covered like the rest."""
import pytest

from app.decide.replies import SENTENCES
from app.understand.hide_personal_data import hide

SAID = "Flat 12, Test Towers, Model Road, near City Bank, 560034"


@pytest.mark.parametrize("language", ["en", "hinglish", "hi", "ta"])
def test_the_hider_finds_nothing_left_to_cover_in_what_we_save(customer, language, tms):
    riya = customer("ADDRESS_ISSUE", language=language)
    shown = riya.say(SAID, "new_address")
    saved = riya.saved()[-1]
    assert "Test Towers" in shown and "Test Towers" not in saved
    # The hider would cover the customer's own words again, and it agrees with our cover.
    failed = {"customer": {"name": "Asha Test"}, "address": {"line1": "Flat 12, Test Towers, Model Road", "pincode": "560034"}}
    assert hide(saved, failed) == saved
    for part in ("12", "Towers", "Model", "City", "560034"):
        assert part not in saved


def test_both_use_the_same_cover():
    from app.conversation.read_back import COVER
    assert COVER in hide("Flat 12, Test Towers", {})
    assert all(COVER in text for text in SENTENCES["ask_confirm_address"].values())
    assert not any(COVER in text for name, texts in SENTENCES.items() if name != "ask_confirm_address" for text in texts.values())
