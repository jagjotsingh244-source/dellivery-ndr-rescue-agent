"""Opening message + STOP check: every word we tell people to send really stops the messages."""
import pytest

from app.decide.replies import SENTENCES
from app.understand.stop_check import STOP_WORDS, is_stop


@pytest.mark.parametrize("language, words", [("en", ["STOP"]), ("hinglish", ["STOP"]), ("hi", ["STOP", "रोको"]),
                                             ("ta", ["STOP", "நிறுத்து"])])
def test_the_words_we_name_are_accepted(language, words):
    named = [w for w in SENTENCES["send_stop"][language].replace(".", " ").replace("।", " ").split()
             if w == "STOP" or w in STOP_WORDS - {"stop"}]
    assert named == words and all(is_stop(word) for word in named)
