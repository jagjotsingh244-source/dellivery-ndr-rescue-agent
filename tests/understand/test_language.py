"""Spot the language: reply in the customer's own language, and follow them when they switch."""
import pytest

from app.understand.language import spot


@pytest.mark.parametrize("text, language", [
    ("Please come tomorrow evening", "en"),
    ("I never ordered this, cancel it", "en"),
    ("kal shaam ko aana", "hinglish"),
    ("bhai parcel kab aayega?", "hinglish"),
    ("Haan, address galat hai", "hinglish"),
    ("Mujhe nahi chahiye, return kar do", "hinglish"),
    ("कल शाम को आइए", "hi"),
    ("मुझे discount चाहिए please", "hi"),          # one English word doesn't make it English
    ("நாளை மாலை வாருங்கள்", "ta"),
    ("naalaikku maalai vaanga", "ta"),              # Tamil in English letters
    ("enakku vendam, thiruppi anuppunga", "ta"),
    ("Aiyyo romba vela irukku, en address thappu pola. [address], pincode [number]. Tuesday morning ku delivery pannunga", "ta"),
    ("Pincode [number] nu sonnen la, andha pincode potu Tuesday morning kondu varanum", "ta"),
    ("[address] nu sonnen la, adhukku aprm Tuesday morning 29 December ku than parcel varanum.", "ta"),
])
def test_the_language_is_spotted_whatever_it_was_before(text, language):
    for before in ("en", "hinglish", "hi", "ta"):
        assert spot(text, before) == language


@pytest.mark.parametrize("text", ["ok", "yes", "5 pm", "👍", "", "[number]", "26/12", "UPI", "STOP", "[address], [number]"])
@pytest.mark.parametrize("before", ["en", "hinglish", "hi", "ta"])
def test_a_short_word_everyone_uses_does_not_switch(text, before):
    assert spot(text, before) == before


@pytest.mark.parametrize("text", ["yes please do", "yes do it", "ok do that", "please do", "do that please", "Hi!"])
def test_the_english_do_is_not_the_hindi_do(text):
    assert spot(text, "en") == "en"


def test_the_hindi_do_still_counts_next_to_another_hindi_word():
    assert spot("bhej do", "en") == spot("return kar do", "en") == "hinglish"
    assert spot("do", "hinglish") == "hinglish"


def test_we_follow_the_customer_each_time_they_switch():
    language = "en"
    seen = []
    for text in ("kal shaam ko aana", "ok", "नहीं, परसों", "sorry, please come on Friday instead"):
        language = spot(text, language)
        seen.append(language)
    assert seen == ["hinglish", "hinglish", "hi", "en"]


def test_our_own_covers_are_not_words():
    assert spot("[name] here, [address] kal aana", "en") == "hinglish"
    assert spot("[hidden] [address]", "ta") == "ta"
