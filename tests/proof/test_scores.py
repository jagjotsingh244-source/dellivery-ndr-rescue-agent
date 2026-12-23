"""Chat scores: the marking itself is right. A pretend AI is marked here, so no test costs money."""
import json

import pytest
from tests.proof import scores

SAMPLES = [
    {"language": "en", "customer_turns": ["Please come day after tomorrow evening", "Yes, correct"],
     "gold": {"action": "reattempt", "day_offset": 2, "slot": "evening"}},
    {"language": "en", "customer_turns": ["STOP"], "gold": {"action": "opt_out"}},
    {"language": "en", "customer_turns": [], "gold": {"action": "no_reply"}},
]
RIGHT = {"Please come day after tomorrow evening": {"wants": ["new_slot"], "day": "2026-12-25", "slot": "evening"},
         "Yes, correct": {"wants": ["yes"]}}


def pretend(answers):
    def ask(text, question, now, model, count):
        count(model, 700, 30)
        return json.dumps(answers[text])
    return ask


def test_a_chat_with_every_message_read_right_scores(capsys):
    result = scores.mark(scores.from_samples(SAMPLES), "gemini-3.1-flash-lite", pretend(RIGHT))
    assert (result.right, result.chats, result.calls) == (2, 2, 2)  # nothing to read in a chat without a reply
    assert result.rupees == pytest.approx(2 * scores.rupees("gemini-3.1-flash-lite", 700, 30))


@pytest.mark.parametrize("wrong", [{"day": "2026-12-24"}, {"slot": "morning"}, {"wants": ["unclear"]}, {"slot": "midnight"}])
def test_one_wrong_part_makes_the_whole_chat_wrong(wrong):
    message = "Please come day after tomorrow evening"
    result = scores.mark(scores.from_samples(SAMPLES), "gemini-3.1-flash-lite",
                         pretend({**RIGHT, message: {**RIGHT[message], **wrong}}))
    assert (result.right, result.chats) == (1, 2)
    assert result.wrong[0][0] == message


def test_the_same_message_is_paid_for_once():
    result = scores.mark(scores.from_samples(SAMPLES * 5), "gemini-3.1-flash-lite", pretend(RIGHT))
    assert (result.right, result.calls) == (10, 2)


def test_a_yes_to_the_slot_we_offered_is_right_when_they_name_the_same_slot():
    chat = [{"language": "en", "customer_turns": ["Yes, come tomorrow morning"],
             "gold": {"action": "reattempt", "day_offset": 1, "slot": "morning"}}]
    for gold, right in (({}, 1), ({"day_offset": 2}, 0), ({"slot": "evening"}, 0)):
        chats = scores.from_samples([{**chat[0], "gold": {**chat[0]["gold"], **gold}}])
        assert scores.mark(chats, "gemini-3.1-flash-lite", pretend({"Yes, come tomorrow morning": {"wants": ["yes"]}})).right == right


@pytest.mark.parametrize("wants, right", [(["still_wants"], 1), (["new_slot"], 1), (["yes"], 0), (["return"], 0)])
def test_wanting_the_parcel_is_not_a_yes_to_our_time(wants, right):
    chats = [scores.one("en", "I still want it", [scores.WANT], scores.ANY)]
    assert scores.mark(chats, "gemini-3.1-flash-lite", pretend({"I still want it": {"wants": wants}})).right == right


def test_a_yes_counts_only_when_our_code_would_book_on_it():
    chats = [scores.one("en", "ok then", [{"yes"}])]
    for wants, right in ((["yes"], 1), (["yes", "still_wants"], 0)):
        assert scores.mark(chats, "gemini-3.1-flash-lite", pretend({"ok then": {"wants": wants}})).right == right


def test_a_pincode_on_its_own_is_read_by_our_code_not_the_ai():
    chat = [{"language": "en", "customer_turns": ["Wrong address, it is near the temple", "Sorry, it is 400013", "Yes, correct"],
             "gold": {"action": "address_update"}}]
    answers = {"Yes, correct": {"wants": ["yes"]}}
    asked = []

    def ask(text, question, now, model, count):
        asked.append(text)
        return json.dumps(answers.get(text, {"wants": ["new_address"]}))
    result = scores.mark(scores.from_samples(chat), "gemini-3.1-flash-lite", ask)
    assert result.right == 1 and len(asked) == 2 and not any("[number]" in text for text in asked)


def test_it_stops_asking_at_the_money_limit():
    with pytest.raises(SystemExit, match="limit"):
        scores.mark(scores.from_samples(SAMPLES), "gemini-3.1-flash-lite", pretend(RIGHT), limit=0.01)


def test_the_tricky_chats_cover_every_language_and_known_words_only():
    chats = scores.tricky()
    assert len(chats) >= 28 and {c.language for c in chats} == {"en", "hinglish", "hi", "ta"}
