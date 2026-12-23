"""Brand settings: a brand lists only what differs, and no brand can switch off a rule."""
from dataclasses import fields
from typing import get_args

import pytest

from app.foundation.brand_settings import ACTIONS, BRANDS, DEFAULT, Settings, for_brand
from app.foundation.handover_shapes import Language


def test_a_brand_we_do_not_know_gets_the_default():
    assert for_brand("A New Brand") == DEFAULT


def test_the_default_allows_every_action_and_all_four_languages():
    assert set(DEFAULT.actions) == {"new_slot", "new_address", "pay_online", "return"}
    assert set(DEFAULT.languages) == set(get_args(Language))


def test_a_brand_only_changes_what_it_lists():
    assert for_brand("Bewakoof") == Settings(tone="friendly", languages=DEFAULT.languages, actions=DEFAULT.actions)


def test_a_customer_gets_their_language_or_the_first_one_the_brand_has():
    two = Settings(languages=("en", "hi"))
    assert [two.language_for(spotted) for spotted in ("hi", "ta")] == ["hi", "en"]


def test_the_rules_are_not_settings():
    """Dates, STOP and "no money promises" have no field here, so a brand can't change them."""
    assert {field.name for field in fields(Settings)} == {"tone", "languages", "actions"}
    with pytest.raises(TypeError):
        Settings(discount=10)


@pytest.mark.parametrize("brand", BRANDS)
def test_every_brand_uses_only_words_we_know(brand):
    settings = for_brand(brand)
    assert settings.tone in ("polite", "friendly") and settings.languages
    assert set(settings.languages) <= set(get_args(Language)) and set(settings.actions) <= set(ACTIONS)
