"""Approved replies: every sentence is ready in all four languages, so none can be missing while a customer waits."""
from string import Formatter
from typing import get_args

import pytest

from app.decide.replies import DAYS, SENTENCES, SLOTS, say
from app.foundation.handover_shapes import Language, Slot

LANGUAGES = set(get_args(Language))


def blanks(sentence):
    return {name for _, name, _, _ in Formatter().parse(sentence) if name is not None}


@pytest.mark.parametrize("name", SENTENCES)
def test_every_sentence_exists_in_all_four_languages_with_the_same_blanks(name):
    assert set(SENTENCES[name]) == LANGUAGES and all(text.strip() for text in SENTENCES[name].values())
    assert len({frozenset(blanks(text)) for text in SENTENCES[name].values()}) == 1


def test_only_the_brand_the_times_and_the_payment_link_can_be_filled_in():
    """So a name, a phone number or an address can never get into a reply by accident."""
    assert set().union(*(blanks(text) for texts in SENTENCES.values() for text in texts.values())) == {"brand", "when", "days", "link"}


def test_every_language_has_words_for_each_day_and_slot():
    assert set(DAYS) == set(SLOTS) == LANGUAGES
    assert all(set(words) == {"today", "tomorrow", *range(7)} for words in DAYS.values())
    assert all(set(words) == set(get_args(Slot)) for words in SLOTS.values())


@pytest.mark.parametrize("language, letters", [("hi", ("\u0900", "\u097F")), ("ta", ("\u0B80", "\u0BFF"))])
def test_hindi_and_tamil_use_their_own_letters(language, letters):
    assert all(any(letters[0] <= c <= letters[1] for c in texts[language]) for texts in SENTENCES.values())


def test_it_fills_in_the_blanks():
    assert say("booked", "en", when="tomorrow morning") == "Done! Your delivery is booked for tomorrow morning."
    assert say("booked", "hi", when="कल सुबह") == "हो गया! आपकी डिलीवरी कल सुबह के लिए बुक हो गई है।"


def test_a_sentence_that_is_not_on_the_list_is_an_error():
    with pytest.raises(KeyError):
        say("ten percent off", "en")
