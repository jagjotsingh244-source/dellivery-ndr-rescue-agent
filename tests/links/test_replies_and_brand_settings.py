"""Approved replies + Brand settings: the brand's tone and languages change the words, never the rules."""
import pytest

from app.conversation import stages
from app.decide.replies import SENTENCES, say
from app.foundation import brand_settings
from app.foundation.brand_settings import Settings, for_brand
from app.foundation.handover_shapes import Facts, Result
from app.timeline import mask_saved
from app.timeline.one_file import open_file


def test_a_friendly_brand_uses_the_friendly_words_where_we_have_them():
    tone = for_brand("Bewakoof").tone
    assert say("thanks", "en", tone) == SENTENCES["thanks_friendly"]["en"] != say("thanks", "en")
    assert say("slot_gone", "en", tone) == say("slot_gone", "en")  # no friendly version, so the usual one


def test_no_brand_can_change_the_money_answer_or_the_stop_line():
    assert [name for name in SENTENCES if name.startswith(("no_promise", "send_stop"))] == ["send_stop", "no_promise"]


@pytest.mark.parametrize("brand, booked", [("Plum", "Done! Your"), ("Bewakoof", "All set! Your")])
def test_a_whole_chat_keeps_the_brands_tone(brand, booked, chat):
    say_ = chat(brand)
    assert say_("yes please").startswith(booked)


def test_a_brand_without_tamil_answers_in_its_first_language(chat, monkeypatch):
    monkeypatch.setitem(brand_settings.BRANDS, "Two", Settings(languages=("en", "hi")))
    assert "is booked for" in chat("Two", "ta")("ஆம், வாருங்கள்")


@pytest.fixture
def chat(tmp_path, monkeypatch):
    monkeypatch.setenv("RECORDS_FILE", str(tmp_path / "records.db"))
    monkeypatch.setattr(stages.understand, "read", lambda *_: (Facts(wants=("yes",)), "test"))

    def start(brand, language="en"):
        with open_file() as db:
            db.execute("INSERT INTO cases (id, awb, brand, reason, language, stage, opened_at) "
                       "VALUES ('c1', 'DLV1', ?, 'CUSTOMER_NOT_REACHABLE', ?, 'new', 'now')", [brand, language])
        mask_saved.remember("c1", {})
        assert "Shall we come" in stages.start("c1")[0]
        return lambda text: stages.reply("c1", text, lambda *_: Result(done=True))[0]
    return start
