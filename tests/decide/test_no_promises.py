"""Never promise money: no discount, refund or free delivery, whatever the customer writes."""
import re

import pytest

from app.decide.no_promises import answer
from app.decide.replies import SENTENCES

# Every way we could talk about giving money away. Only the sentence that says no may use these words.
MONEY = re.compile(r"discount|refund|free|cash ?back|coupon|voucher|cheaper|price|money|% ?|₹|\brs\b|rupee|\boff\b|chhoot|muft|sasta|paise"
                   r"|छूट|डिस्काउंट|रिफ|मुफ़?्त|फ्री|सस्ता|कीमत|क़ीमत|₹|रुप|कैशबैक|वापस"
                   r"|தள்ளுபடி|ரீஃபண்ட்|இலவச|விலை|ரூபா|கேஷ்பேக்|திரும்ப", re.I)
SAYS_NO = {"en": "can't promise", "hinglish": "vaada nahi", "hi": "वादा नहीं", "ta": "உறுதியளிக்க முடியாது"}


@pytest.mark.parametrize("name", [name for name in SENTENCES if name != "no_promise"])
def test_no_other_sentence_talks_about_money_off(name):
    for text in SENTENCES[name].values():
        assert not MONEY.search(text), text


@pytest.mark.parametrize("language", SAYS_NO)
def test_the_one_that_does_says_no(language):
    assert MONEY.search(SENTENCES["no_promise"][language]) and SAYS_NO[language] in SENTENCES["no_promise"][language]


def test_a_discount_is_refused_and_the_real_request_still_counts():
    said, wants = answer(("prepaid", "discount"), "en")
    assert "can't promise a discount" in said and wants == {"prepaid"}


def test_yes_if_you_give_me_a_discount_is_not_a_yes():
    assert answer(("yes", "discount"), "en")[1] == set()


def test_without_a_money_question_it_says_nothing():
    assert answer(("yes",), "en") == ("", {"yes"})
