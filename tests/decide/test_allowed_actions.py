"""What's allowed: the reason decides what we ask first, and the brand's list decides what we may do."""
import pytest

from app.conversation import stages
from app.conversation.opening import first_question
from app.decide.allowed_actions import may_ask, split
from app.foundation import brand_settings
from app.foundation.brand_settings import Settings
from app.foundation.handover_shapes import Booking, Facts, Result
from app.timeline import mask_saved
from app.timeline.event_log import steps
from app.timeline.one_file import open_file


@pytest.fixture
def strict(monkeypatch):
    """A made-up brand that allows no online payment and no returns."""
    monkeypatch.setitem(brand_settings.BRANDS, "Strict", Settings(actions=("new_slot", "new_address")))


def test_riya_and_arjun_get_different_choices_first():
    asked = {reason: may_ask(first_question(reason), "Plum") for reason in ("ADDRESS_ISSUE", "COD_NOT_READY")}
    assert asked == {"ADDRESS_ISSUE": "address", "COD_NOT_READY": "pay_online"}


def test_by_default_a_customer_can_ask_for_anything_whatever_the_courier_said():
    wants = {"new_slot", "new_address", "prepaid", "return", "never_ordered"}
    assert split(wants, "Plum") == (wants, set())


def test_what_the_brand_does_not_allow_is_taken_out_and_the_rest_still_counts(strict):
    assert split({"new_slot", "prepaid", "yes"}, "Strict") == ({"new_slot", "yes"}, {"pay_online"})
    assert split({"never_ordered"}, "Strict") == (set(), {"return"})


def test_we_never_offer_what_the_brand_does_not_allow(strict):
    assert may_ask("pay_online", "Strict") == may_ask("return", "Strict") == "slot"


def test_a_new_slot_is_always_allowed(monkeypatch):
    """Without it we would have nothing left to offer."""
    monkeypatch.setitem(brand_settings.BRANDS, "Nothing", Settings(actions=()))
    assert split({"new_slot"}, "Nothing") == ({"new_slot"}, set()) and may_ask("address", "Nothing") == "slot"


def test_in_a_chat_the_customer_hears_that_it_is_not_possible(strict, tmp_path, monkeypatch):
    monkeypatch.setenv("RECORDS_FILE", str(tmp_path / "records.db"))
    with open_file() as db:
        db.execute("INSERT INTO cases (id, awb, brand, reason, language, stage, opened_at) "
                   "VALUES ('c1', 'DLV1', 'Strict', 'COD_NOT_READY', 'en', 'new', 'now')")
    mask_saved.remember("c1", {})
    assert "pay online" not in stages.start("c1")[0]
    jobs = []

    def say(*wants):
        monkeypatch.setattr(stages.understand, "read", lambda *_: (Facts(wants=wants), "test"))
        return stages.reply("c1", "...", lambda _, new: jobs.extend(new) or Result(done=True))[0]
    answer = say("prepaid")
    assert answer.startswith("Sorry, that isn't possible for this order. Shall we come") and jobs == []
    both = say("prepaid", "discount")
    assert "can't promise" in both and "isn't possible" in both
    with open_file() as db:
        assert ("not allowed: pay_online", "it is not on the brand's list") in [(s["what"], s["why"]) for s in steps(db, "DLV1")]
    say("yes")
    assert [type(job) for job in jobs] == [Booking]


def test_a_brand_without_returns_only_asks_for_another_pincode(strict):
    assert may_ask("pincode_or_return", "Strict") == "pincode" and may_ask("pincode_or_return", "Plum") == "pincode_or_return"
