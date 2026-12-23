"""What's allowed + Brand settings: each brand's own list is really used, and a new brand can do everything."""
import pytest

from app.decide.allowed_actions import split
from app.foundation import brand_settings
from app.foundation.brand_settings import ACTIONS, Settings

WANT = {"new_address": "new_address", "pay_online": "prepaid", "return": "return"}


@pytest.mark.parametrize("action", WANT)
def test_taking_one_action_off_the_list_refuses_only_that_one(action, monkeypatch):
    monkeypatch.setitem(brand_settings.BRANDS, "Test", Settings(actions=tuple(a for a in ACTIONS if a != action)))
    assert split(set(WANT.values()), "Test") == (set(WANT.values()) - {WANT[action]}, {action})
    assert split(set(WANT.values()), "A New Brand") == (set(WANT.values()), set())
