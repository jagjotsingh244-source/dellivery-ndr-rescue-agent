"""Approved replies + Spot the language: whatever language we spot, our answer is ready in that same language."""
from typing import get_args

import pytest

from app.decide.replies import SENTENCES, say
from app.foundation.handover_shapes import Language
from app.understand.language import spot

WROTE = {"en": "please come tomorrow", "hinglish": "kal shaam ko aana", "hi": "कल शाम को आना", "ta": "naalaikku kaalaila vaanga"}


@pytest.mark.parametrize("language", get_args(Language))
def test_the_answer_is_in_the_language_we_spotted(language):
    before = "en" if language != "en" else "hi"  # they switched, so staying in the old language would be wrong
    spotted = spot(WROTE[language], before)
    assert spotted == language and say("ask_want_it", spotted) == SENTENCES["ask_want_it"][language]


@pytest.mark.parametrize("language", get_args(Language))
def test_our_own_questions_really_are_in_that_language(language):
    """So a Hindi sentence can't end up in the Tamil column."""
    for name in (name for name in SENTENCES if name.startswith("ask_")):
        assert spot(SENTENCES[name][language], None) == language, name
