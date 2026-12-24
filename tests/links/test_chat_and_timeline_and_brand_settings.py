"""Chat and timeline + Brand settings: the desk sees the same settings that the agent uses for this brand."""
from app.conversation.read_back import find
from app.decide import allowed_actions
from app.foundation import brand_settings
from app.foundation.brand_settings import Settings
from app.ops_console import chat_and_timeline
from app.timeline.one_file import open_file


def seen(case):
    with open_file() as db:
        number = db.execute("SELECT rowid FROM cases WHERE id = ?", [case.id]).fetchone()[0]
        return chat_and_timeline.show(db, number)["settings"], find(db, case.id)


def test_a_brand_without_its_own_settings_shows_the_usual_ones(customer):
    settings, _ = seen(customer(brand="Plum"))
    assert settings == {"own": False, "tone": "polite", "languages": ("en", "hinglish", "hi", "ta"),
                        "actions": {"new_slot": True, "new_address": True, "pay_online": True, "return": True}}


def test_our_example_brand_shows_its_friendly_tone(customer):
    settings, _ = seen(customer(brand="Bewakoof"))
    assert settings["own"] and settings["tone"] == "friendly"


def test_what_the_desk_sees_is_what_the_agent_does(customer, monkeypatch):
    monkeypatch.setitem(brand_settings.BRANDS, "Plum", Settings(languages=("en", "hi"), actions=("new_slot", "new_address")))
    settings, case = seen(customer(brand="Plum", language="ta"))
    assert settings["languages"] == ("en", "hi") and case["language"] == "en"  # a Tamil customer gets the brand's first language
    refused = allowed_actions.split({"new_slot", "return", "prepaid"}, "Plum")[1]
    assert {action for action, allowed in settings["actions"].items() if not allowed} == refused == {"return", "pay_online"}
