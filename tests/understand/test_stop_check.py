"""STOP check: the whole message must be the stop word. The AI reads everything else."""
import pytest

from app.understand.stop_check import is_stop


@pytest.mark.parametrize("text", [
    "stop", "STOP", " Stop. ", "STOP!!", "\"stop\"", "stop 🙏", "🛑 STOP\n", "🛑\ufe0f STOP", "ＳＴＯＰ",
    "roko", "रोको", "रोको।", "स्टॉप", "niruthu", "நிறுத்து", "ஸ்டாப்!",
])
def test_a_single_stop_word_is_a_stop(text):
    assert is_stop(text)


@pytest.mark.parametrize("text", [
    "landmark Bus Stop", "bus stop", "Stop 5, MG Road", "non-stop", "stopp",
    "mujhe message mat bhejo", "please stop messaging me", "मुझे मैसेज मत भेजो",
    "come tomorrow evening and stop messaging me", "don't stop",
    "yes", "", "   ", "!!", "🛑",
])
def test_everything_else_goes_to_the_ai(text):
    assert not is_stop(text)
